from collections.abc import Mapping
from typing import Any

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from app.modules.source_data.errors import SourceDataNotFoundError
from app.modules.source_data.schemas import (
    AffiliationType,
    Customer,
    CustomerType,
    PaginatedResponse,
    PaginationParams,
)


CUSTOMER_COLUMNS = """
    customer_id,
    customer_code,
    customer_type,
    customer_name,
    tax_code,
    address,
    phone_number,
    email,
    customer_status,
    created_date,
    affiliated_qtdnd_id,
    affiliation_type
"""


def _customer_from_mapping(row: Mapping[Any, Any]) -> Customer:
    data = dict(row)
    return Customer(
        **data,
        total_approved_amount=None,
        coopbank_outstanding_principal=None,
        as_of_date=None,
    )


class CustomerService:
    def list_customers(
        self,
        db: Session,
        pagination: PaginationParams,
        customer_types: list[CustomerType] | None,
        customer_statuses: list[str] | None,
        affiliation_types: list[AffiliationType] | None,
        search: str | None,
    ) -> PaginatedResponse[Customer]:
        filters = ["1 = 1"]
        params: dict[str, object] = {
            "offset": (pagination.page - 1) * pagination.page_size,
            "limit": pagination.page_size,
        }

        if search:
            filters.append(
                "(customer_code ILIKE :search "
                "OR customer_name ILIKE :search "
                "OR COALESCE(tax_code, '') ILIKE :search)"
            )
            params["search"] = f"%{search}%"

        if customer_types:
            filters.append("customer_type IN :customer_types")
            params["customer_types"] = customer_types
        if customer_statuses:
            filters.append("customer_status IN :customer_statuses")
            params["customer_statuses"] = customer_statuses
        if affiliation_types:
            filters.append("affiliation_type IN :affiliation_types")
            params["affiliation_types"] = affiliation_types

        where_clause = " AND ".join(filters)
        count_sql = text(f"""
            SELECT COUNT(*) FROM oltp.customer
            WHERE {where_clause}
        """)
        for name in ("customer_types", "customer_statuses", "affiliation_types"):
            if name in params:
                count_sql = count_sql.bindparams(bindparam(name, expanding=True))
        total = db.execute(count_sql, params).scalar_one()

        list_sql = text(f"""
            SELECT {CUSTOMER_COLUMNS}
            FROM oltp.customer
            WHERE {where_clause}
            ORDER BY customer_id
            OFFSET :offset LIMIT :limit
        """)
        for name in ("customer_types", "customer_statuses", "affiliation_types"):
            if name in params:
                list_sql = list_sql.bindparams(bindparam(name, expanding=True))
        rows = db.execute(list_sql, params).mappings().all()
        items = [_customer_from_mapping(row) for row in rows]

        total_pages = (
            (total + pagination.page_size - 1) // pagination.page_size
            if total > 0
            else 0
        )
        return PaginatedResponse(
            items=items,
            total=total,
            page=pagination.page,
            page_size=pagination.page_size,
            total_pages=total_pages,
        )

    def get_customer(self, db: Session, customer_id: int) -> Customer:
        sql = text(f"""
            SELECT {CUSTOMER_COLUMNS}
            FROM oltp.customer
            WHERE customer_id = :customer_id
        """)
        row = db.execute(sql, {"customer_id": customer_id}).mappings().one_or_none()
        if row is None:
            raise SourceDataNotFoundError()
        return _customer_from_mapping(row)
