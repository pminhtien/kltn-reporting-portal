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
