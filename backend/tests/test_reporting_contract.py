"""Kiểm thử contract reporting BC01 bằng mock, không kết nối CSDL."""

from datetime import date
from decimal import Decimal
from typing import Any, cast

from sqlalchemy.orm import Session

from app.modules.reporting.service import ReportingService


class FakeResult:
    def __init__(self, rows: list[dict[str, Any]] | dict[str, Any]) -> None:
        self.rows = rows

    def mappings(self) -> "FakeResult":
        return self

    def one(self) -> dict[str, Any]:
        assert isinstance(self.rows, dict)
        return self.rows

    def all(self) -> list[dict[str, Any]]:
        assert isinstance(self.rows, list)
        return self.rows


class FakeSession:
    def __init__(
        self,
        summary: dict[str, Any],
        items: list[dict[str, Any]],
        option_rows: list[list[dict[str, Any]]] | None = None,
    ) -> None:
        self.summary = summary
        self.items = items
        self.option_rows = option_rows or []
        self.calls: list[tuple[str, dict[str, object]]] = []

    def execute(
        self,
        statement: Any,
        params: dict[str, object] | None = None,
    ) -> FakeResult:
        sql = str(statement)
        self.calls.append((sql, params or {}))
        if "COUNT(*) AS total" in sql:
            return FakeResult(self.summary)
        if "ORDER BY" in sql and "OFFSET :offset" in sql:
            return FakeResult(self.items)
        if self.option_rows:
            rows = self.option_rows.pop(0)
            if "date_trunc('month', MIN" in sql:
                return FakeResult(rows[0])
            return FakeResult(rows)
        raise AssertionError("Unexpected SQL")


def make_bc01_item() -> dict[str, Any]:
    return {
        "branch_id": 1,
        "branch_name": "Chi nhánh mô phỏng",
        "customer_id": 10,
        "customer_code": "CUS-010",
        "customer_name": "Khách hàng mô phỏng",
        "customer_type": "INDIVIDUAL",
        "loan_contract_id": 20,
        "contract_no": "CON-020",
        "disbursement_id": 30,
        "debt_note_no": "DN-030",
        "loan_product_id": 40,
        "product_name": "Sản phẩm mô phỏng",
        "opening_balance": Decimal("1000000"),
        "disbursement_amount": Decimal("250000"),
        "principal_collected": Decimal("100000"),
        "ending_balance": Decimal("1150000"),
        "balance_change": Decimal("150000"),
    }


def make_bc02_item() -> dict[str, Any]:
    return {
        "branch_id": 1,
        "branch_name": "Chi nhánh mô phỏng",
        "customer_id": 10,
        "customer_code": "CUS-010",
        "customer_name": "Khách hàng mô phỏng",
        "customer_type": "INDIVIDUAL",
        "loan_contract_id": 20,
        "contract_no": "CON-020",
        "disbursement_id": 30,
        "debt_note_no": "DN-030",
        "loan_product_id": 40,
        "product_name": "Sản phẩm mô phỏng",
        "ending_balance": Decimal("1150000"),
        "debt_group_code": 2,
        "previous_debt_group_code": 1,
        "bad_debt_amount": Decimal("0"),
        "overdue_principal_amount": Decimal("100000"),
        "dpd": 15,
    }


def make_bc03_item() -> dict[str, Any]:
    return {
        "branch_id": 1,
        "branch_name": "Chi nhánh mô phỏng",
        "customer_id": 10,
        "customer_code": "CUS-010",
        "customer_name": "Khách hàng mô phỏng",
        "loan_contract_id": 20,
        "contract_no": "CON-020",
        "disbursement_id": 30,
        "debt_note_no": "DN-030",
        "loan_product_id": 40,
        "product_name": "Sản phẩm mô phỏng",
        "cum_principal_due": Decimal("500000"),
        "cum_principal_paid": Decimal("300000"),
        "unpaid_principal_due": Decimal("200000"),
        "cum_interest_due": Decimal("100000"),
        "cum_interest_paid": Decimal("80000"),
        "unpaid_interest_due": Decimal("20000"),
        "current_maturity_date": date(2027, 1, 31),
        "days_to_maturity": 300,
        "restructure_count": 0,
    }


def make_bc04_item() -> dict[str, Any]:
    return {
        "branch_id": 1,
        "branch_name": "Chi nhánh mô phỏng",
        "customer_id": 10,
        "customer_code": "CUS-010",
        "customer_name": "Khách hàng mô phỏng",
        "customer_type": "INDIVIDUAL",
        "loan_contract_id": 20,
        "contract_no": "CON-020",
        "loan_product_id": 40,
        "product_name": "Sản phẩm mô phỏng",
        "ending_principal_balance": Decimal("1150000"),
        "allocated_collateral_value": Decimal("1500000"),
        "coverage_ratio": Decimal("1.304347826"),
        "monthly_monitoring_count": 1,
        "last_monitoring_date": date(2026, 10, 20),
        "days_since_last_monitoring": 11,
        "misuse_case_count": 0,
        "misuse_amount": Decimal("0"),
    }


def make_bc05_item() -> dict[str, Any]:
    return {
        "branch_id": 1,
        "branch_name": "Chi nhánh mô phỏng",
        "branch_count": 1,
        "customer_id": 10,
        "customer_code": "QTDND-010",
        "customer_name": "QTDND mô phỏng",
        "qtdnd_code": "Q-010",
        "coopbank_outstanding": Decimal("1000000"),
        "own_total_outstanding": Decimal("5000000"),
        "own_overdue_amount": Decimal("500000"),
        "own_bad_debt_amount": Decimal("100000"),
        "own_npl_ratio": Decimal("0.02"),
        "capital_adequacy_ratio": Decimal("12.50"),
        "internal_credit_rating": "A",
        "operating_status": "NORMAL",
        "intervention_status": "NONE",
        "reporting_compliance_status": "COMPLIANT",
        "actual_observation_date": date(2026, 10, 31),
    }


def test_list_bc01_uses_parameterized_period_filters_and_totals() -> None:
    summary = {
        "total": 1,
        "opening_balance": Decimal("1000000"),
        "disbursement_amount": Decimal("250000"),
        "principal_collected": Decimal("100000"),
        "ending_balance": Decimal("1150000"),
        "balance_change": Decimal("150000"),
    }
    db = FakeSession(summary, [make_bc01_item()])

    response = ReportingService().list_bc01(
        db=cast(Session, db),
        from_month=date(2025, 2, 1),
        to_month=date(2025, 3, 1),
        branch_id=1,
        loan_product_id=40,
        customer_type="INDIVIDUAL",
        search="CUS",
        page=2,
        page_size=20,
        sort_by="ending_balance",
        sort_direction="desc",
    )

    assert response.total == 1
    assert response.items[0].ending_balance == Decimal("1150000")
    assert response.totals.balance_change == Decimal("150000")
    assert response.period.from_month == date(2025, 2, 1)
    assert response.period.to_month == date(2025, 3, 1)
    assert db.calls[0][1]["search"] == "%CUS%"
    assert db.calls[0][1]["offset"] == 20
    assert "date_trunc('month'" in db.calls[0][0]
    assert "ROW_NUMBER()" in db.calls[0][0]
    assert "ORDER BY ending_balance DESC, disbursement_sk ASC" in db.calls[1][0]


def test_filter_options_maps_actual_dimensions() -> None:
    db = FakeSession(
        summary={},
        items=[],
        option_rows=[
            [{"branch_id": 1, "label": "Chi nhánh A"}],
            [{"loan_product_id": 2, "label": "Sản phẩm B"}],
            [{"value": "INDIVIDUAL"}],
            [{"from_month": date(2025, 1, 1), "to_month": date(2026, 10, 1)}],
        ],
    )

    result = ReportingService().filter_options(cast(Session, db))

    assert result.branches[0].value == "1"
    assert result.loan_products[0].label == "Sản phẩm B"
    assert result.customer_types[0].label == "Cá nhân"
    assert result.period.to_month == date(2026, 10, 1)


def test_list_bc02_uses_parameterized_filters_and_totals() -> None:
    summary = {
        "total": 1,
        "ending_balance": Decimal("1150000"),
        "bad_debt_amount": Decimal("0"),
        "overdue_principal_amount": Decimal("100000"),
        "bad_debt_ratio": Decimal("0"),
        "overdue_ratio": Decimal("0.086956522"),
    }
    db = FakeSession(summary, [make_bc02_item()])
    response = ReportingService().list_bc02(
        db=cast(Session, db),
        report_month=date(2026, 10, 1),
        branch_id=1,
        loan_product_id=40,
        customer_type="INDIVIDUAL",
        debt_group=2,
        dpd_min=10,
        dpd_max=20,
        search="CUS",
        page=1,
        page_size=20,
        sort_by="ending_balance",
        sort_direction="desc",
    )
    assert response.items[0].debt_group_code == 2
    assert response.totals.overdue_principal_amount == Decimal("100000")
    assert db.calls[0][1]["dpd_min"] == 10
    assert "CASE WHEN dg.debt_group_code >= 3" in db.calls[0][0]


def test_list_bc03_uses_saved_maturity_and_obligation_fields() -> None:
    summary = {
        "total": 1,
        "cum_principal_due": Decimal("500000"),
        "cum_principal_paid": Decimal("300000"),
        "unpaid_principal_due": Decimal("200000"),
        "cum_interest_due": Decimal("100000"),
        "cum_interest_paid": Decimal("80000"),
        "unpaid_interest_due": Decimal("20000"),
    }
    db = FakeSession(summary, [make_bc03_item()])
    response = ReportingService().list_bc03(
        db=cast(Session, db),
        report_month=date(2026, 10, 1),
        branch_id=None,
        loan_product_id=None,
        obligation_status="HAS_UNPAID",
        restructure_status=None,
        maturity_from=date(2026, 10, 1),
        maturity_to=date(2027, 12, 31),
        search=None,
        page=1,
        page_size=20,
        sort_by="current_maturity_date",
        sort_direction="asc",
    )
    assert response.items[0].unpaid_principal_due == Decimal("200000")
    assert response.items[0].days_to_maturity == 300
    assert db.calls[0][1]["obligation_status"] == "HAS_UNPAID"


def test_list_bc04_aggregates_disbursement_to_contract_grain() -> None:
    summary = {
        "total": 1,
        "ending_principal_balance": Decimal("1150000"),
        "allocated_collateral_value": Decimal("1500000"),
        "coverage_ratio": Decimal("1.304347826"),
        "monthly_monitoring_count": 1,
        "misuse_amount": Decimal("0"),
    }
    db = FakeSession(summary, [make_bc04_item()])
    response = ReportingService().list_bc04(
        db=cast(Session, db),
        report_month=date(2026, 10, 1),
        branch_id=None,
        loan_product_id=None,
        customer_type=None,
        monitoring_status="HAS_MONITORING",
        misuse_status="NORMAL",
        search=None,
        page=1,
        page_size=20,
        sort_by="coverage_ratio",
        sort_direction="desc",
    )
    assert response.items[0].coverage_ratio == Decimal("1.304347826")
    assert "disbursement_contract_aggregates" in db.calls[0][0]
    assert "GROUP BY f.contract_sk" in db.calls[0][0]


def test_list_bc05_keeps_own_and_coopbank_debt_separate() -> None:
    summary = {
        "total": 1,
        "coopbank_outstanding": Decimal("1000000"),
        "own_total_outstanding": Decimal("5000000"),
        "own_overdue_amount": Decimal("500000"),
        "own_bad_debt_amount": Decimal("100000"),
        "own_npl_ratio": Decimal("0.02"),
    }
    db = FakeSession(summary, [make_bc05_item()])
    response = ReportingService().list_bc05(
        db=cast(Session, db),
        report_month=date(2026, 10, 1),
        branch_id=None,
        qtdnd_customer_id=10,
        operating_status="NORMAL",
        credit_rating="A",
        compliance_status="COMPLIANT",
        search=None,
        page=1,
        page_size=20,
        sort_by="own_npl_ratio",
        sort_direction="desc",
    )
    assert response.items[0].coopbank_outstanding == Decimal("1000000")
    assert response.items[0].own_total_outstanding == Decimal("5000000")
    assert "coopbank_debt" in db.calls[0][0]
