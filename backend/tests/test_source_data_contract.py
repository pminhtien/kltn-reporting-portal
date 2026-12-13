"""Kiểm thử contract source-data bằng mock, không kết nối CSDL."""

from decimal import Decimal
from datetime import date

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.database import get_db
from app.main import create_app
from app.modules.source_data.errors import (
    SourceDataCancelledError,
    SourceDataConnectionError,
    SourceDataNotFoundError,
    SourceDataQueryError,
    SourceDataTimeoutError,
)
from app.modules.source_data.router import get_source_data_service
from app.modules.source_data.schemas import (
    Customer,
    PaginatedResponse,
)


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


class FakeService:
    def __init__(self, error: Exception | None = None):
        self.error = error

    def list_customers(self, pagination, _customer_types, _customer_statuses,
                       _affiliation_types):
        del _customer_types, _customer_statuses, _affiliation_types
        if self.error is not None:
            raise self.error
        return PaginatedResponse[Customer](
            items=[make_customer()],
            total=1,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=1,
        )

    def get_customer(self, _customer_id):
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
    app.dependency_overrides[get_source_data_service] = lambda: service
    app.dependency_overrides[get_db] = lambda: object()


def test_has_exactly_17_source_data_get_routes(app):
    paths = app.openapi()["paths"]
    source_paths = {
        path for path in paths
        if path.startswith("/api/v1/source-data")
    }
    assert source_paths == EXPECTED_SOURCE_DATA_PATHS
    assert all("get" in paths[path] for path in source_paths)


def test_default_service_returns_501_before_database(client):
    response = client.get("/api/v1/source-data/customers")
    assert response.status_code == 501
    assert response.json() == {
        "detail": {
            "code": "SOURCE_DATA_SERVICE_NOT_IMPLEMENTED",
            "message": "Dịch vụ dữ liệu nguồn chưa được triển khai.",
        }
    }


def test_get_db_503_is_preserved(app, client):
    app.dependency_overrides[get_source_data_service] = lambda: FakeService()

    def unavailable_db():
        raise HTTPException(
            status_code=503,
            detail={"code": "DB_UNAVAILABLE", "message": "Không thể kết nối."},
        )

    app.dependency_overrides[get_db] = unavailable_db
    response = client.get("/api/v1/source-data/customers")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "DB_UNAVAILABLE"


def test_pagination_success_and_decimal_serialization(app, client):
    override_service(app, FakeService())
    response = client.get("/api/v1/source-data/customers?page=1&page_size=20")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["total_pages"] == 1
    assert data["items"][0]["total_approved_amount"] == "125000000"
    assert data["items"][0]["coopbank_outstanding_principal"] is None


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


class FakeDbError(Exception):
    def __init__(self, sqlstate):
        super().__init__(sqlstate)
        self.sqlstate = sqlstate


@pytest.mark.parametrize(
    "sqlstate,status",
    [
        ("08006", 503),
        ("57014", 500),
        ("55P03", 500),
    ],
)
def test_sqlstate_classification(app, client, sqlstate, status):
    error = OperationalError("SELECT", {}, FakeDbError(sqlstate))
    override_service(app, FakeService(error))
    response = client.get("/api/v1/source-data/customers/1")
    assert response.status_code == status


def test_health_contract_is_unchanged(client):
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_openapi_has_source_data_query_contract(app):
    schema = app.openapi()
    customers = schema["paths"]["/api/v1/source-data/customers"]["get"]
    parameters = {item["name"] for item in customers["parameters"]}
    assert {"page", "page_size", "customer_type", "customer_status",
            "affiliation_type"} <= parameters
