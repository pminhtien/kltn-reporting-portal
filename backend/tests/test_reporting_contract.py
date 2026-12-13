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
