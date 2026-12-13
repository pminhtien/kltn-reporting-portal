from unittest.mock import MagicMock

import pytest

from app.modules.data_mart.service import DataMartService


def test_data_mart_rejects_column_outside_table_allowlist() -> None:
    db = MagicMock()
    columns = MagicMock()
    columns.scalars.return_value.all.return_value = ["customer_id", "customer_name"]
    db.execute.return_value = columns

    with pytest.raises(ValueError):
        DataMartService().rows(
            db,
            "dim_customer",
            page=1,
            page_size=20,
            search=None,
            period=None,
            filter_column="secret_column",
            filter_value="x",
        )


def test_data_mart_rejects_period_for_dimension() -> None:
    db = MagicMock()
    columns = MagicMock()
    columns.scalars.return_value.all.return_value = ["customer_id", "customer_name"]
    db.execute.return_value = columns

    with pytest.raises(ValueError):
        DataMartService().rows(
            db,
            "dim_customer",
            page=1,
            page_size=20,
            search=None,
            period=MagicMock(),
            filter_column=None,
            filter_value=None,
        )


def test_fact_loaded_at_uses_max_etl_loaded_at() -> None:
    db = MagicMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = "2026-12-14 00:00:00"
    db.execute.return_value = result

    value = DataMartService()._fact_loaded_at(
        db,
        "fact_disbursement_monthly",
    )

    assert value == "2026-12-14 00:00:00"
    sql = str(db.execute.call_args.args[0])
    assert "MAX(etl_loaded_at)" in sql
