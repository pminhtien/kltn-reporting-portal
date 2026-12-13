from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, cast

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.data_mart.schemas import (
    DataMartOverview,
    DataMartRows,
    DataMartTable,
    DataMartTableName,
)


TABLE_CONFIG: dict[DataMartTableName, dict[str, str]] = {
    "dim_date": {
        "kind": "DIMENSION",
        "label": "Ngày",
        "description": "Danh mục ngày và thuộc tính cuối tháng.",
        "grain": "Một dòng cho mỗi ngày.",
    },
    "dim_customer": {
        "kind": "DIMENSION",
        "label": "Khách hàng",
        "description": "Danh mục khách hàng dùng trong Data Mart.",
        "grain": "Một dòng cho mỗi khách hàng.",
    },
    "dim_branch": {
        "kind": "DIMENSION",
        "label": "Chi nhánh",
        "description": "Danh mục chi nhánh.",
        "grain": "Một dòng cho mỗi chi nhánh.",
    },
    "dim_loan_contract": {
        "kind": "DIMENSION",
        "label": "Hợp đồng vay",
        "description": "Danh mục hợp đồng vay.",
        "grain": "Một dòng cho mỗi hợp đồng.",
    },
    "dim_loan_disbursement": {
        "kind": "DIMENSION",
        "label": "Giấy nhận nợ",
        "description": "Danh mục giấy nhận nợ.",
        "grain": "Một dòng cho mỗi giấy nhận nợ.",
    },
    "dim_loan_product": {
        "kind": "DIMENSION",
        "label": "Sản phẩm vay",
        "description": "Danh mục sản phẩm vay.",
        "grain": "Một dòng cho mỗi sản phẩm.",
    },
    "dim_debt_group": {
        "kind": "DIMENSION",
        "label": "Nhóm nợ",
        "description": "Danh mục nhóm nợ 1–5.",
        "grain": "Một dòng cho mỗi nhóm nợ.",
    },
    "fact_contract_monthly": {
        "kind": "FACT",
        "label": "Fact hợp đồng tháng",
        "description": "Chỉ số hợp đồng theo kỳ.",
        "grain": "Ngày kỳ × hợp đồng.",
    },
    "fact_disbursement_monthly": {
        "kind": "FACT",
        "label": "Fact giấy nhận nợ tháng",
        "description": "Chỉ số giấy nhận nợ theo kỳ.",
        "grain": "Ngày kỳ × giấy nhận nợ.",
    },
    "fact_qtdnd_monthly": {
        "kind": "FACT",
        "label": "Fact QTDND tháng",
        "description": "Chỉ số hoạt động QTDND theo kỳ.",
        "grain": "Ngày kỳ × khách hàng QTDND.",
    },
}

FACT_TABLES = {
    "fact_contract_monthly",
    "fact_disbursement_monthly",
    "fact_qtdnd_monthly",
}

GRAIN_COLUMNS: dict[DataMartTableName, tuple[str, ...]] = {
    "dim_date": ("date_sk",),
    "dim_customer": ("customer_sk",),
    "dim_branch": ("branch_sk",),
    "dim_loan_contract": ("contract_sk",),
    "dim_loan_disbursement": ("disbursement_sk",),
    "dim_loan_product": ("product_sk",),
    "dim_debt_group": ("debt_group_sk",),
    "fact_contract_monthly": ("date_sk", "contract_sk"),
    "fact_disbursement_monthly": ("date_sk", "disbursement_sk"),
    "fact_qtdnd_monthly": ("date_sk", "customer_sk"),
}


def _json_value(value: Any) -> str | int | float | bool | None:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return str(value)


class DataMartService:
    def _columns(self, db: Session, table_name: DataMartTableName) -> list[str]:
        rows = db.execute(
            text("""
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema='datamart' AND table_name=:table_name
                ORDER BY ordinal_position
            """),
            {"table_name": table_name},
        ).scalars().all()
        return [str(column) for column in rows]

    def _latest_loaded_at(self, db: Session) -> datetime | None:
        exists = db.execute(
            text("SELECT to_regclass('etl.etl_run')")
        ).scalar_one_or_none()

    def _fact_loaded_at(
        self,
        db: Session,
        table_name: DataMartTableName,
    ) -> datetime | None:
        return db.execute(
            text(f"""
                SELECT MAX(etl_loaded_at)
                FROM datamart.{table_name}
            """)
        ).scalar_one_or_none()
        if exists is None:
            return None
        return db.execute(
            text("""
                SELECT finished_at
                FROM etl.etl_run
                WHERE status='SUCCESS'
                ORDER BY finished_at DESC
                LIMIT 1
            """)
        ).scalar_one_or_none()

    def overview(self, db: Session) -> DataMartOverview:
        latest_loaded_at = self._latest_loaded_at(db)
        tables: list[DataMartTable] = []
        for table_name, config in TABLE_CONFIG.items():
            columns = self._columns(db, table_name)
            row_count = db.execute(
                text(f"SELECT COUNT(*) FROM datamart.{table_name}")
            ).scalar_one()
            data_from: date | None = None
            data_to: date | None = None
            if table_name in FACT_TABLES:
                period = db.execute(
                    text(f"""
                        SELECT MIN(d.calendar_date), MAX(d.calendar_date)
                        FROM datamart.{table_name} f
                        JOIN datamart.dim_date d ON d.date_sk=f.date_sk
                    """)
                ).one()
                data_from, data_to = period
                loaded_at = self._fact_loaded_at(db, table_name)
            elif table_name == "dim_date":
                period = db.execute(
                    text("""
                        SELECT MIN(calendar_date), MAX(calendar_date)
                        FROM datamart.dim_date
                    """)
                ).one()
                data_from, data_to = period
                loaded_at = latest_loaded_at
            else:
                loaded_at = latest_loaded_at
            tables.append(DataMartTable(
                name=table_name,
                kind=cast(Literal["DIMENSION", "FACT"], config["kind"]),
                label=config["label"],
                description=config["description"],
                grain=config["grain"],
                row_count=int(row_count),
                data_from=data_from,
                data_to=data_to,
                loaded_at=loaded_at,
                columns=columns,
            ))
        return DataMartOverview(
            tables=tables,
            latest_loaded_at=latest_loaded_at,
        )

    def rows(
        self,
        db: Session,
        table_name: DataMartTableName,
        page: int,
        page_size: int,
        search: str | None,
        period: date | None,
        filter_column: str | None,
        filter_value: str | None,
    ) -> DataMartRows:
        columns = self._columns(db, table_name)
        if filter_column is not None and filter_column not in columns:
            raise ValueError("Cột lọc không thuộc bảng Data Mart.")
        if period is not None and table_name not in FACT_TABLES:
            raise ValueError("Bảng Dimension không hỗ trợ lọc theo kỳ.")

        quoted = db.get_bind().dialect.identifier_preparer.quote
        quoted_columns = ", ".join(quoted(column) for column in columns)
        filters = ["1=1"]
        params: dict[str, object] = {
            "offset": (page - 1) * page_size,
            "limit": page_size,
        }
        if search:
            text_columns = db.execute(
                text("""
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema='datamart'
                      AND table_name=:table_name
                      AND data_type IN ('text','character varying','character')
                    ORDER BY ordinal_position
                """),
                {"table_name": table_name},
            ).scalars().all()
            search_filters = [
                f"CAST({quoted(str(column))} AS TEXT) ILIKE :search"
                for column in text_columns
            ]
            if search_filters:
                filters.append(f"({' OR '.join(search_filters)})")
                params["search"] = f"%{search}%"
        if period is not None:
            filters.append(
                "date_sk=TO_CHAR("
                "(date_trunc('month', CAST(:period AS date)) "
                "+ INTERVAL '1 month - 1 day')::date,"
                "'YYYYMMDD')::INTEGER"
            )
            params["period"] = period
        if filter_column is not None and filter_value is not None:
            filters.append(
                f"CAST({quoted(filter_column)} AS TEXT)=:filter_value"
            )
            params["filter_value"] = filter_value
        where_clause = " AND ".join(filters)
        total = db.execute(
            text(f"""
                SELECT COUNT(*) FROM datamart.{table_name}
                WHERE {where_clause}
            """),
            params,
        ).scalar_one()
        grain_columns = GRAIN_COLUMNS[table_name]
        order_columns = ", ".join(
            quoted(column) for column in grain_columns
        )
        rows = db.execute(
            text(f"""
                SELECT {quoted_columns}
                FROM datamart.{table_name}
                WHERE {where_clause}
                ORDER BY {order_columns}
                OFFSET :offset LIMIT :limit
            """),
            params,
        ).mappings().all()
        items = [
            {key: _json_value(value) for key, value in dict(row).items()}
            for row in rows
        ]
        total_pages = (
            (int(total) + page_size - 1) // page_size
            if int(total) > 0 else 0
        )
        return DataMartRows(
            table_name=table_name,
            columns=columns,
            items=items,
            total=int(total),
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
