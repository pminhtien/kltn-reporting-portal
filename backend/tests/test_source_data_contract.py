"""Kiểm thử contract source-data bằng mock, không kết nối CSDL."""

from decimal import Decimal
from datetime import date
from typing import cast

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import TypeAdapter, ValidationError
from sqlalchemy.exc import OperationalError, TimeoutError as SQLAlchemyTimeoutError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.main import create_app
from app.modules.source_data.errors import (
    SourceDataCancelledError,
    SourceDataConnectionError,
    SourceDataNotFoundError,
    SourceDataQueryError,
    SourceDataTimeoutError,
)
from app.modules.source_data.router import (
    get_customer_service,
    get_source_data_service,
)
from app.modules.source_data.schemas import (
    AffiliationType,
    AllocationType,
    Contract,
    ContractStatus,
    Customer,
    CustomerType,
    Disbursement,
    DisbursementStatus,
    FilterOptionsResponse,
    InterestRateType,
    MonitoringResult,
    MonitoringType,
    PaginatedResponse,
    PaginationParams,
    RepaymentSchedule,
    RepaymentScheduleDetail,
    TransactionType,
)
from app.modules.source_data.service import CustomerService


EXPECTED_SOURCE_DATA_PATHS = {
    "/api/v1/source-data/customers",
    "/api/v1/source-data/customers/{customer_id}",
    "/api/v1/source-data/contracts",
    "/api/v1/source-data/contracts/{contract_id}",
    "/api/v1/source-data/disbursements",
    "/api/v1/source-data/disbursements/{disbursement_id}",
    "/api/v1/source-data/repayment-schedules",
    "/api/v1/source-data/repayment-schedules/{schedule_id}",
    "/api/v1/source-data/transactions",
    "/api/v1/source-data/transactions/{loan_transaction_id}",
    "/api/v1/source-data/collaterals",
    "/api/v1/source-data/collaterals/{collateral_id}",
    "/api/v1/source-data/post-disbursement-monitoring",
    "/api/v1/source-data/post-disbursement-monitoring/{monitoring_id}",
    "/api/v1/source-data/qtdnd-operations",
    "/api/v1/source-data/qtdnd-operations/{snapshot_id}",
    "/api/v1/source-data/filter-options",
}


def make_customer() -> Customer:
    return Customer(
        customer_id=1,
        customer_code="CUS-001",
        customer_type="INDIVIDUAL",
        customer_name="Khách hàng mô phỏng",
        tax_code=None,
        address=None,
        phone_number=None,
        email=None,
        customer_status="ACTIVE",
        created_date=date(2026, 1, 1),
        affiliated_qtdnd_id=None,
        affiliation_type=None,
        total_approved_amount=Decimal("125000000"),
        coopbank_outstanding_principal=None,
        as_of_date=date(2026, 12, 13),
    )


def make_contract() -> Contract:
    return Contract(
        loan_contract_id=10,
        contract_no="CON-010",
        customer_id=1,
        branch_id=2,
        loan_product_id=3,
        credit_officer_id=None,
        contract_date=date(2026, 1, 1),
        effective_date=None,
        approved_amount=Decimal("1000000"),
        disbursement_method=None,
        repayment_method=None,
        contract_status="ACTIVE",
        total_disbursement_amount=Decimal("900000"),
        principal_paid=Decimal("100000"),
        normal_interest_paid=Decimal("10000"),
        overdue_interest_paid=None,
        fee_paid=Decimal("500"),
        remaining_principal=Decimal("800000"),
        as_of_date=date(2026, 12, 13),
    )


def make_disbursement() -> Disbursement:
    return Disbursement(
        disbursement_id=20,
        debt_note_no="DN-020",
        loan_contract_id=10,
        disbursement_date=date(2026, 1, 2),
        disbursement_amount=Decimal("900000"),
        maturity_date=date(2027, 1, 2),
        disbursement_status="POSTED",
        interest_rates=[],
        principal_paid=Decimal("100000"),
        normal_interest_paid=Decimal("10000"),
        overdue_interest_paid=None,
        fee_paid=Decimal("500"),
        remaining_principal=Decimal("800000"),
        normal_interest_rate=Decimal("0.1200"),
        overdue_interest_rate=None,
        as_of_date=date(2026, 12, 13),
    )


def make_schedule() -> RepaymentSchedule:
    detail = RepaymentScheduleDetail(
        schedule_detail_id=30,
        schedule_id=40,
        installment_no=1,
        due_date=date(2026, 2, 2),
        principal_due=Decimal("100000"),
        interest_due=Decimal("10000"),
        normal_interest_due=Decimal("9000"),
        overdue_interest_due=Decimal("1000"),
        fee_due=Decimal("500"),
    )
    return RepaymentSchedule(
        schedule_id=40,
        disbursement_id=20,
        restructure_id=None,
        schedule_version=1,
        effective_from=date(2026, 1, 1),
        details=[detail],
        total_principal_due=Decimal("100000"),
        total_normal_interest_due=Decimal("9000"),
        total_overdue_interest_due=Decimal("1000"),
        total_fee_due=Decimal("500"),
        as_of_date=date(2026, 12, 13),
    )


class FakeService:
    def __init__(self, error: Exception | None = None):
        self.error = error
        self.seen_db = None

    def list_customers(self, db, pagination, _customer_types,
                       _customer_statuses, _affiliation_types, _search):
        self.seen_db = db
        del _customer_types, _customer_statuses, _affiliation_types, _search
        if self.error is not None:
            raise self.error
        return PaginatedResponse[Customer](
            items=[make_customer()],
            total=1,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=1,
        )

    def get_customer(self, db, _customer_id):
        self.seen_db = db
        del _customer_id
        if self.error is not None:
            raise self.error
        return make_customer()


@pytest.fixture
def app():
    application = create_app()
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
def client(app):
    return TestClient(app)


def override_service(app, service):
    app.dependency_overrides[get_customer_service] = lambda: service
    app.dependency_overrides[get_db] = lambda: object()


def test_has_exactly_17_source_data_get_routes(app):
    paths = app.openapi()["paths"]
    source_paths = {
        path for path in paths
        if path.startswith("/api/v1/source-data")
    }
    assert source_paths == EXPECTED_SOURCE_DATA_PATHS
    assert all("get" in paths[path] for path in source_paths)


def test_unimplemented_service_returns_501_before_database(client):
    response = client.get("/api/v1/source-data/contracts")
    assert response.status_code == 501
    assert response.json() == {
        "detail": {
            "code": "SOURCE_DATA_SERVICE_NOT_IMPLEMENTED",
            "message": "Dịch vụ dữ liệu nguồn chưa được triển khai.",
        }
    }


def test_get_db_503_is_preserved(app, client):
    app.dependency_overrides[get_customer_service] = lambda: FakeService()

    def unavailable_db():
        raise HTTPException(
            status_code=503,
            detail={"code": "DB_UNAVAILABLE", "message": "Không thể kết nối."},
        )

    app.dependency_overrides[get_db] = unavailable_db
    response = client.get("/api/v1/source-data/customers")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "DB_UNAVAILABLE"


def test_db_session_is_forwarded_to_service(app, client):
    service = FakeService()
    db = object()
    app.dependency_overrides[get_customer_service] = lambda: service
    app.dependency_overrides[get_db] = lambda: db
    response = client.get("/api/v1/source-data/customers")
    assert response.status_code == 200
    assert service.seen_db is db


def test_pagination_success_and_decimal_serialization(app, client):
    override_service(app, FakeService())
    response = client.get("/api/v1/source-data/customers?page=1&page_size=20")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["total_pages"] == 1
    assert data["items"][0]["total_approved_amount"] == "125000000"
    assert data["items"][0]["coopbank_outstanding_principal"] is None


def test_business_derived_fields_and_nulls_are_serialized():
    contract = make_contract().model_dump(mode="json")
    disbursement = make_disbursement().model_dump(mode="json")
    schedule = make_schedule().model_dump(mode="json")

    assert contract["total_disbursement_amount"] == "900000"
    assert contract["remaining_principal"] == "800000"
    assert contract["as_of_date"] == "2026-12-13"
    assert disbursement["principal_paid"] == "100000"
    assert disbursement["normal_interest_paid"] == "10000"
    assert disbursement["overdue_interest_paid"] is None
    assert disbursement["normal_interest_rate"] == "0.1200"
    assert disbursement["overdue_interest_rate"] is None
    assert disbursement["as_of_date"] == "2026-12-13"
    assert schedule["details"][0]["normal_interest_due"] == "9000"
    assert schedule["details"][0]["overdue_interest_due"] == "1000"
    assert schedule["total_fee_due"] == "500"


@pytest.mark.parametrize(
    "adapter,valid_values",
    [
        (TypeAdapter(CustomerType), ["INDIVIDUAL", "CORPORATE", "QTDND"]),
        (TypeAdapter(AffiliationType), ["MEMBER", "STAFF"]),
        (TypeAdapter(ContractStatus), ["ACTIVE", "CANCELLED"]),
        (TypeAdapter(DisbursementStatus), ["POSTED", "CANCELLED"]),
        (TypeAdapter(TransactionType), ["REPAYMENT", "PREPAYMENT"]),
        (
            TypeAdapter(AllocationType),
            ["PRINCIPAL", "NORMAL_INTEREST", "OVERDUE_INTEREST", "FEE"],
        ),
        (TypeAdapter(InterestRateType), ["NORMAL", "OVERDUE"]),
        (
            TypeAdapter(MonitoringType),
            [
                "REMOTE_MONITORING",
                "USE_OF_FUNDS_CHECK",
                "COLLATERAL_CHECK",
                "REPAYMENT_CHECK",
            ],
        ),
        (TypeAdapter(MonitoringResult), ["NORMAL", "VIOLATION_FOUND"]),
    ],
)
def test_ddl_enum_literals(adapter, valid_values):
    for value in valid_values:
        assert adapter.validate_python(value) == value
    with pytest.raises(ValidationError):
        adapter.validate_python("UNKNOWN")


def test_filter_options_match_query_params_and_ddl_groups(app):
    schema = app.openapi()
    expected_fields = {
        "branches",
        "loan_products",
        "customer_types",
        "customer_statuses",
        "affiliation_types",
        "contract_statuses",
        "disbursement_statuses",
        "transaction_types",
        "monitoring_types",
        "monitoring_results",
        "collateral_types",
        "collateral_statuses",
        "qtdnd_operating_statuses",
        "qtdnd_intervention_statuses",
        "qtdnd_reporting_compliance_statuses",
    }
    assert set(FilterOptionsResponse.model_fields) == expected_fields
    assert set(
        item["name"]
        for item in schema["paths"]["/api/v1/source-data/customers"]["get"][
            "parameters"
        ]
    ) >= {"customer_type", "customer_status", "affiliation_type"}
    assert set(
        item["name"]
        for item in schema["paths"]["/api/v1/source-data/contracts"]["get"][
            "parameters"
        ]
    ) >= {"branch_id", "loan_product_id", "contract_status"}


@pytest.mark.parametrize(
    "url",
    [
        "/api/v1/source-data/customers?page=0",
        "/api/v1/source-data/customers?page_size=101",
        "/api/v1/source-data/customers/0",
        "/api/v1/source-data/customers?customer_type=UNKNOWN",
        "/api/v1/source-data/contracts?branch_id=0",
        "/api/v1/source-data/contracts?date_from=2026-12-13&date_to=2026-12-12",
    ],
)
def test_invalid_input_has_source_data_422_envelope(app, client, url):
    override_service(app, FakeService())
    app.dependency_overrides[get_source_data_service] = lambda: FakeService()
    response = client.get(url)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "VALIDATION_ERROR"
    assert detail["message"] == "Dữ liệu đầu vào không hợp lệ."
    if "errors" in detail:
        assert isinstance(detail["errors"], list)
    assert "input" not in response.text


def test_valid_enum_and_null_contract(app, client):
    override_service(app, FakeService())
    response = client.get(
        "/api/v1/source-data/customers?customer_type=INDIVIDUAL"
    )
    assert response.status_code == 200
    assert response.json()["items"][0]["affiliation_type"] is None


@pytest.mark.parametrize(
    "error,status,code",
    [
        (SourceDataNotFoundError(), 404, "NOT_FOUND"),
        (SourceDataQueryError(), 500, "QUERY_ERROR"),
        (SourceDataTimeoutError(), 504, "QUERY_TIMEOUT"),
        (SourceDataCancelledError(), 499, "REQUEST_CANCELLED"),
        (SourceDataConnectionError(), 503, "DB_CONNECTION_LOST"),
    ],
)
def test_classified_source_data_errors(app, client, error, status, code):
    override_service(app, FakeService(error))
    response = client.get("/api/v1/source-data/customers/1")
    assert response.status_code == status
    assert response.json()["detail"]["code"] == code


class FakeDiagnostic:
    def __init__(self, message_primary):
        self.message_primary = message_primary
        self.message_detail = None
        self.context = None


class FakeDbError(Exception):
    def __init__(self, sqlstate, message_primary=None):
        super().__init__(sqlstate)
        self.sqlstate = sqlstate
        self.diag = FakeDiagnostic(message_primary) if message_primary else None


@pytest.mark.parametrize(
    "sqlstate,message,status,code",
    [
        ("08006", None, 503, "DB_CONNECTION_LOST"),
        (
            "57014",
            "canceling statement due to statement timeout",
            504,
            "STATEMENT_TIMEOUT",
        ),
        (
            "57014",
            "canceling statement due to user request",
            499,
            "REQUEST_CANCELLED",
        ),
        ("57014", "canceling statement due to an unknown reason", 500, "QUERY_ERROR"),
        (
            "55P03",
            "canceling statement due to lock timeout",
            504,
            "LOCK_TIMEOUT",
        ),
        ("55P03", "lock not available", 500, "QUERY_ERROR"),
    ],
)
def test_sqlstate_classification(app, client, sqlstate, message, status, code):
    error = OperationalError("SELECT", {}, FakeDbError(sqlstate, message))
    override_service(app, FakeService(error))
    response = client.get("/api/v1/source-data/customers/1")
    assert response.status_code == status
    assert response.json()["detail"]["code"] == code


def test_connection_invalidated_is_503(app, client):
    error = OperationalError(
        "SELECT",
        {},
        FakeDbError("HY000"),
        connection_invalidated=True,
    )
    override_service(app, FakeService(error))
    response = client.get("/api/v1/source-data/customers/1")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "DB_CONNECTION_LOST"


def test_generic_sqlalchemy_timeout_is_504(app, client):
    error = SQLAlchemyTimeoutError("SELECT", {}, FakeDbError("HYT00"))
    override_service(app, FakeService(error))
    response = client.get("/api/v1/source-data/customers/1")
    assert response.status_code == 504
    assert response.json()["detail"]["code"] == "QUERY_TIMEOUT"


def test_health_contract_is_unchanged(client):
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_cors_allows_localhost_frontend(client):
    origin = "http://localhost:5173"
    response = client.get(
        "/api/v1/health/live",
        headers={"Origin": origin},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin


class FakeCustomerResult:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return self

    def all(self):
        return self.rows

    def one_or_none(self):
        return self.rows[0] if self.rows else None

    def scalar_one(self):
        return self.rows[0]


class FakeCustomerSession:
    def __init__(self, detail_rows=None):
        self.calls = []
        self.detail_rows = detail_rows

    def execute(self, statement, params):
        sql = str(statement)
        self.calls.append((sql, params))
        if "COUNT(*)" in sql:
            return FakeCustomerResult([1])
        if "WHERE customer_id = :customer_id" in sql:
            rows = (
                self.detail_rows
                if self.detail_rows is not None
                else [make_customer().model_dump(
                    exclude={
                        "total_approved_amount",
                        "coopbank_outstanding_principal",
                        "as_of_date",
                    }
                )]
            )
            return FakeCustomerResult(rows)
        return FakeCustomerResult([make_customer().model_dump(
            exclude={
                "total_approved_amount",
                "coopbank_outstanding_principal",
                "as_of_date",
            }
        )])


def test_customer_service_queries_parameterized_oltp_customer():
    db = FakeCustomerSession()
    service = CustomerService()
    result = service.list_customers(
        cast(Session, db),
        PaginationParams(page=2, page_size=10),
        ["INDIVIDUAL"],
        ["ACTIVE"],
        ["MEMBER"],
        "  Nguyễn  ",
    )

    assert result.total == 1
    assert result.page == 2
    assert result.total_pages == 1
    assert result.items[0].total_approved_amount is None
    assert result.items[0].coopbank_outstanding_principal is None
    assert result.items[0].as_of_date is None
    count_sql, count_params = db.calls[0]
    list_sql, list_params = db.calls[1]
    assert "FROM oltp.customer" in count_sql
    assert ":search" in count_sql
    assert "customer_types" in count_sql
    assert "customer_statuses" in count_sql
    assert "affiliation_types" in count_sql
    assert "Nguyễn" not in count_sql
    assert count_params["search"] == "%  Nguyễn  %"
    assert list_params["offset"] == 10
    assert list_params["limit"] == 10
    assert "ORDER BY customer_id" in list_sql


def test_customer_service_detail_returns_not_found():
    db = FakeCustomerSession(detail_rows=[])
    service = CustomerService()
    with pytest.raises(SourceDataNotFoundError):
        service.get_customer(cast(Session, db), 999)


def test_openapi_has_source_data_query_contract(app):
    schema = app.openapi()
    customers = schema["paths"]["/api/v1/source-data/customers"]["get"]
    parameters = {item["name"] for item in customers["parameters"]}
    assert {"page", "page_size", "customer_type", "customer_status",
            "affiliation_type", "search"} <= parameters
    responses = customers["responses"]
    assert (
        responses["422"]["content"]["application/json"]["schema"]["$ref"]
        == "#/components/schemas/ValidationErrorEnvelope"
    )
    assert (
        responses["404"]["content"]["application/json"]["schema"]["$ref"]
        == "#/components/schemas/ErrorEnvelope"
    )
    assert (
        responses["501"]["content"]["application/json"]["schema"]["$ref"]
        == "#/components/schemas/ErrorEnvelope"
    )
