from collections.abc import Mapping
from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.reporting.schemas import (
    BC01AvailablePeriod,
    BC01CustomerType,
    BC01FilterOptions,
    BC01Item,
    BC01Period,
    BC01Response,
    BC01SortBy,
    BC01SortDirection,
    BC01Totals,
    FilterOption,
)


BC01_BASE_SQL = """
WITH period_dates AS (
    SELECT
        date_trunc('month', CAST(:from_month AS date))::date AS from_month,
        (date_trunc('month', CAST(:to_month AS date))
            + interval '1 month - 1 day')::date AS to_month
),
period_facts AS (
    SELECT
        f.disbursement_sk,
        d.calendar_date,
        f.monthly_disbursed_amount,
        f.monthly_principal_collected,
        f.ending_principal_balance
    FROM datamart.fact_disbursement_monthly f
    JOIN datamart.dim_date d ON d.date_sk = f.date_sk
    CROSS JOIN period_dates p
    WHERE d.calendar_date >= p.from_month
      AND d.calendar_date <= p.to_month
),
period_aggregates AS (
    SELECT
        disbursement_sk,
        SUM(monthly_disbursed_amount) AS disbursement_amount,
        SUM(monthly_principal_collected) AS principal_collected
    FROM period_facts
    GROUP BY disbursement_sk
),
opening_ranked AS (
    SELECT
        f.disbursement_sk,
        f.ending_principal_balance,
        ROW_NUMBER() OVER (
            PARTITION BY f.disbursement_sk
            ORDER BY d.calendar_date DESC
        ) AS row_no
    FROM datamart.fact_disbursement_monthly f
    JOIN datamart.dim_date d ON d.date_sk = f.date_sk
    CROSS JOIN period_dates p
    WHERE d.calendar_date < p.from_month
),
opening_balances AS (
    SELECT disbursement_sk, ending_principal_balance
    FROM opening_ranked
    WHERE row_no = 1
),
ending_ranked AS (
    SELECT
        f.disbursement_sk,
        f.ending_principal_balance,
        ROW_NUMBER() OVER (
            PARTITION BY f.disbursement_sk
            ORDER BY d.calendar_date DESC
        ) AS row_no
    FROM datamart.fact_disbursement_monthly f
    JOIN datamart.dim_date d ON d.date_sk = f.date_sk
    CROSS JOIN period_dates p
    WHERE d.calendar_date <= p.to_month
),
ending_balances AS (
    SELECT disbursement_sk, ending_principal_balance
    FROM ending_ranked
    WHERE row_no = 1
),
dimension_keys AS (
    SELECT
        disbursement_sk,
        MAX(contract_sk) AS contract_sk,
        MAX(customer_sk) AS customer_sk,
        MAX(branch_sk) AS branch_sk,
        MAX(product_sk) AS product_sk
    FROM datamart.fact_disbursement_monthly
    GROUP BY disbursement_sk
),
base AS (
    SELECT
        p.disbursement_sk,
        COALESCE(o.ending_principal_balance, 0) AS opening_balance,
        p.disbursement_amount,
        p.principal_collected,
        e.ending_principal_balance
    FROM period_aggregates p
    JOIN ending_balances e ON e.disbursement_sk = p.disbursement_sk
    LEFT JOIN opening_balances o ON o.disbursement_sk = p.disbursement_sk
),
filtered AS (
    SELECT
        b.branch_id,
        b.branch_name,
        c.customer_id,
        c.customer_code,
        c.customer_name,
        c.customer_type,
        dc.loan_contract_id,
        dc.contract_no,
        dd.disbursement_id,
        dd.debt_note_no,
        p.loan_product_id,
        p.product_name,
        base.opening_balance,
        base.disbursement_amount,
        base.principal_collected,
        base.ending_principal_balance AS ending_balance,
        base.ending_principal_balance - base.opening_balance AS balance_change,
        dd.disbursement_sk
    FROM base
    JOIN dimension_keys k ON k.disbursement_sk = base.disbursement_sk
    JOIN datamart.dim_loan_disbursement dd
        ON dd.disbursement_sk = base.disbursement_sk
    JOIN datamart.dim_loan_contract dc
        ON dc.contract_sk = k.contract_sk
    JOIN datamart.dim_customer c
        ON c.customer_sk = k.customer_sk
    JOIN datamart.dim_branch b
        ON b.branch_sk = k.branch_sk
    JOIN datamart.dim_loan_product p
        ON p.product_sk = k.product_sk
    WHERE dc.contract_status = 'ACTIVE'
      AND dd.disbursement_status = 'POSTED'
      AND (
          CAST(:branch_id AS integer) IS NULL
          OR b.branch_id = CAST(:branch_id AS integer)
      )
      AND (
          CAST(:loan_product_id AS integer) IS NULL
          OR p.loan_product_id = CAST(:loan_product_id AS integer)
      )
      AND (
          CAST(:customer_type AS varchar) IS NULL
          OR c.customer_type = CAST(:customer_type AS varchar)
      )
      AND (
          CAST(:search AS text) IS NULL
          OR c.customer_code ILIKE CAST(:search AS text)
          OR c.customer_name ILIKE CAST(:search AS text)
          OR dc.contract_no ILIKE CAST(:search AS text)
          OR dd.debt_note_no ILIKE CAST(:search AS text)
      )
)
"""


SORT_EXPRESSIONS: dict[BC01SortBy, str] = {
    "customer_code": "customer_code",
    "customer_name": "customer_name",
    "contract_no": "contract_no",
    "debt_note_no": "debt_note_no",
    "branch_name": "branch_name",
    "product_name": "product_name",
    "opening_balance": "opening_balance",
    "disbursement_amount": "disbursement_amount",
    "principal_collected": "principal_collected",
    "ending_balance": "ending_balance",
    "balance_change": "balance_change",
}


def _item_from_mapping(row: Mapping[Any, Any]) -> BC01Item:
    return BC01Item(**dict(row))


class ReportingService:
    def list_bc01(
        self,
        db: Session,
        from_month: date,
        to_month: date,
        branch_id: int | None,
        loan_product_id: int | None,
        customer_type: BC01CustomerType | None,
        search: str | None,
        page: int,
        page_size: int,
        sort_by: BC01SortBy,
        sort_direction: BC01SortDirection,
    ) -> BC01Response:
        params: dict[str, object] = {
            "from_month": from_month,
            "to_month": to_month,
            "branch_id": branch_id,
            "loan_product_id": loan_product_id,
            "customer_type": customer_type,
            "search": f"%{search}%" if search else None,
            "offset": (page - 1) * page_size,
            "limit": page_size,
        }

        summary_sql = text(f"""
            {BC01_BASE_SQL}
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(opening_balance), 0) AS opening_balance,
                COALESCE(SUM(disbursement_amount), 0) AS disbursement_amount,
                COALESCE(SUM(principal_collected), 0) AS principal_collected,
                COALESCE(SUM(ending_balance), 0) AS ending_balance,
                COALESCE(SUM(balance_change), 0) AS balance_change
            FROM filtered
        """)
        summary = db.execute(summary_sql, params).mappings().one()

        order_expression = SORT_EXPRESSIONS[sort_by]
        direction = "ASC" if sort_direction == "asc" else "DESC"
        items_sql = text(f"""
            {BC01_BASE_SQL}
            SELECT
                branch_id,
                branch_name,
                customer_id,
                customer_code,
                customer_name,
                customer_type,
                loan_contract_id,
                contract_no,
                disbursement_id,
                debt_note_no,
                loan_product_id,
                product_name,
                opening_balance,
                disbursement_amount,
                principal_collected,
                ending_balance,
                balance_change
            FROM filtered
            ORDER BY {order_expression} {direction}, disbursement_sk ASC
            OFFSET :offset LIMIT :limit
        """)
        rows = db.execute(items_sql, params).mappings().all()

        total = int(summary["total"])
        total_pages = (
            (total + page_size - 1) // page_size
            if total > 0
            else 0
        )
        return BC01Response(
            items=[_item_from_mapping(row) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            totals=BC01Totals(
                opening_balance=summary["opening_balance"],
                disbursement_amount=summary["disbursement_amount"],
                principal_collected=summary["principal_collected"],
                ending_balance=summary["ending_balance"],
                balance_change=summary["balance_change"],
            ),
            period=BC01Period(from_month=from_month, to_month=to_month),
        )

    def filter_options(self, db: Session) -> BC01FilterOptions:
        branches = db.execute(text("""
            SELECT branch_id, branch_name AS label
            FROM datamart.dim_branch
            ORDER BY branch_name
        """)).mappings().all()
        products = db.execute(text("""
            SELECT loan_product_id, product_name AS label
            FROM datamart.dim_loan_product
            WHERE product_status = 'ACTIVE'
            ORDER BY product_name
        """)).mappings().all()
        customer_types = db.execute(text("""
            SELECT DISTINCT customer_type AS value
            FROM datamart.dim_customer
            ORDER BY customer_type
        """)).mappings().all()
        period = db.execute(text("""
            SELECT
                date_trunc('month', MIN(d.calendar_date))::date AS from_month,
                date_trunc('month', MAX(d.calendar_date))::date AS to_month
            FROM datamart.fact_disbursement_monthly f
            JOIN datamart.dim_date d ON d.date_sk = f.date_sk
        """)).mappings().one()

        return BC01FilterOptions(
            branches=[
                FilterOption(value=str(row["branch_id"]), label=row["label"])
                for row in branches
            ],
            loan_products=[
                FilterOption(value=str(row["loan_product_id"]), label=row["label"])
                for row in products
            ],
            customer_types=[
                FilterOption(
                    value=row["value"],
                    label={
                        "INDIVIDUAL": "Cá nhân",
                        "CORPORATE": "Doanh nghiệp",
                        "QTDND": "QTDND",
                    }.get(row["value"], row["value"]),
                )
                for row in customer_types
            ],
            period=BC01AvailablePeriod(
                from_month=period["from_month"],
                to_month=period["to_month"],
            ),
        )
