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
    BC02FilterOptions,
    BC02Item,
    BC02Period,
    BC02Response,
    BC02SortBy,
    BC02SortDirection,
    BC02Totals,
    BC03FilterOptions,
    BC03Item,
    BC03ObligationStatus,
    BC03Period,
    BC03RestructureStatus,
    BC03Response,
    BC03SortBy,
    BC03SortDirection,
    BC03Totals,
    BC04FilterOptions,
    BC04Item,
    BC04MonitoringStatus,
    BC04MisuseStatus,
    BC04Period,
    BC04Response,
    BC04SortBy,
    BC04SortDirection,
    BC04Totals,
    BC05FilterOptions,
    BC05Item,
    BC05Period,
    BC05Response,
    BC05SortBy,
    BC05SortDirection,
    BC05Totals,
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


BC02_BASE_SQL = """
WITH period_facts AS (
    SELECT f.*
    FROM datamart.fact_disbursement_monthly f
    JOIN datamart.dim_date d ON d.date_sk = f.date_sk
    WHERE d.calendar_date >= date_trunc('month', CAST(:report_month AS date))
      AND d.calendar_date <= (date_trunc('month', CAST(:report_month AS date))
          + interval '1 month - 1 day')::date
),
filtered AS (
    SELECT
        b.branch_id, b.branch_name,
        c.customer_id, c.customer_code, c.customer_name, c.customer_type,
        dc.loan_contract_id, dc.contract_no,
        dd.disbursement_id, dd.debt_note_no,
        p.loan_product_id, p.product_name,
        f.ending_principal_balance AS ending_balance,
        dg.debt_group_code,
        f.prev_debt_group_code AS previous_debt_group_code,
        CASE WHEN dg.debt_group_code >= 3 THEN f.ending_principal_balance ELSE 0 END AS bad_debt_amount,
        f.overdue_principal_amount,
        f.dpd,
        f.disbursement_sk
    FROM period_facts f
    JOIN datamart.dim_loan_disbursement dd ON dd.disbursement_sk = f.disbursement_sk
    JOIN datamart.dim_loan_contract dc ON dc.contract_sk = f.contract_sk
    JOIN datamart.dim_customer c ON c.customer_sk = f.customer_sk
    JOIN datamart.dim_branch b ON b.branch_sk = f.branch_sk
    JOIN datamart.dim_loan_product p ON p.product_sk = f.product_sk
    JOIN datamart.dim_debt_group dg ON dg.debt_group_sk = f.debt_group_sk
    WHERE dc.contract_status = 'ACTIVE'
      AND dd.disbursement_status = 'POSTED'
      AND (CAST(:branch_id AS integer) IS NULL OR b.branch_id = CAST(:branch_id AS integer))
      AND (CAST(:loan_product_id AS integer) IS NULL OR p.loan_product_id = CAST(:loan_product_id AS integer))
      AND (CAST(:customer_type AS varchar) IS NULL OR c.customer_type = CAST(:customer_type AS varchar))
      AND (CAST(:debt_group AS integer) IS NULL OR dg.debt_group_code = CAST(:debt_group AS integer))
      AND (CAST(:dpd_min AS integer) IS NULL OR f.dpd >= CAST(:dpd_min AS integer))
      AND (CAST(:dpd_max AS integer) IS NULL OR f.dpd <= CAST(:dpd_max AS integer))
      AND (
          CAST(:search AS text) IS NULL
          OR c.customer_code ILIKE CAST(:search AS text)
          OR c.customer_name ILIKE CAST(:search AS text)
          OR dc.contract_no ILIKE CAST(:search AS text)
          OR dd.debt_note_no ILIKE CAST(:search AS text)
      )
)
"""


BC03_BASE_SQL = """
WITH period_facts AS (
    SELECT f.*
    FROM datamart.fact_disbursement_monthly f
    JOIN datamart.dim_date d ON d.date_sk = f.date_sk
    WHERE d.calendar_date >= date_trunc('month', CAST(:report_month AS date))
      AND d.calendar_date <= (date_trunc('month', CAST(:report_month AS date))
          + interval '1 month - 1 day')::date
),
filtered AS (
    SELECT
        b.branch_id, b.branch_name,
        c.customer_id, c.customer_code, c.customer_name,
        dc.loan_contract_id, dc.contract_no,
        dd.disbursement_id, dd.debt_note_no,
        p.loan_product_id, p.product_name,
        f.cum_principal_due, f.cum_principal_paid, f.unpaid_principal_due,
        f.cum_interest_due, f.cum_interest_paid, f.unpaid_interest_due,
        f.current_maturity_date, f.days_to_maturity, f.restructure_count,
        f.overdue_principal_amount,
        f.disbursement_sk
    FROM period_facts f
    JOIN datamart.dim_loan_disbursement dd ON dd.disbursement_sk = f.disbursement_sk
    JOIN datamart.dim_loan_contract dc ON dc.contract_sk = f.contract_sk
    JOIN datamart.dim_customer c ON c.customer_sk = f.customer_sk
    JOIN datamart.dim_branch b ON b.branch_sk = f.branch_sk
    JOIN datamart.dim_loan_product p ON p.product_sk = f.product_sk
    WHERE dc.contract_status = 'ACTIVE'
      AND dd.disbursement_status = 'POSTED'
      AND (CAST(:branch_id AS integer) IS NULL OR b.branch_id = CAST(:branch_id AS integer))
      AND (CAST(:loan_product_id AS integer) IS NULL OR p.loan_product_id = CAST(:loan_product_id AS integer))
      AND (
          CAST(:obligation_status AS varchar) IS NULL
          OR (CAST(:obligation_status AS varchar) = 'NO_UNPAID'
              AND f.unpaid_principal_due = 0 AND f.unpaid_interest_due = 0)
          OR (CAST(:obligation_status AS varchar) = 'HAS_UNPAID'
              AND (f.unpaid_principal_due > 0 OR f.unpaid_interest_due > 0))
          OR (CAST(:obligation_status AS varchar) = 'OVERDUE'
              AND f.overdue_principal_amount > 0)
      )
      AND (
          CAST(:restructure_status AS varchar) IS NULL
          OR (CAST(:restructure_status AS varchar) = 'RESTRUCTURED' AND f.restructure_count > 0)
          OR (CAST(:restructure_status AS varchar) = 'NOT_RESTRUCTURED' AND f.restructure_count = 0)
      )
      AND (CAST(:maturity_from AS date) IS NULL OR f.current_maturity_date >= CAST(:maturity_from AS date))
      AND (CAST(:maturity_to AS date) IS NULL OR f.current_maturity_date <= CAST(:maturity_to AS date))
      AND (
          CAST(:search AS text) IS NULL
          OR c.customer_code ILIKE CAST(:search AS text)
          OR c.customer_name ILIKE CAST(:search AS text)
          OR dc.contract_no ILIKE CAST(:search AS text)
          OR dd.debt_note_no ILIKE CAST(:search AS text)
      )
)
"""


BC04_BASE_SQL = """
WITH contract_period AS (
    SELECT
        f.contract_sk, f.customer_sk, f.branch_sk, f.product_sk,
        f.allocated_collateral_value, f.monthly_monitoring_count,
        f.last_monitoring_date, f.days_since_last_monitoring
    FROM datamart.fact_contract_monthly f
    JOIN datamart.dim_date d ON d.date_sk = f.date_sk
    WHERE d.calendar_date >= date_trunc('month', CAST(:report_month AS date))
      AND d.calendar_date <= (date_trunc('month', CAST(:report_month AS date))
          + interval '1 month - 1 day')::date
),
disbursement_contract_aggregates AS (
    SELECT
        f.contract_sk,
        SUM(f.ending_principal_balance) AS ending_principal_balance,
        SUM(f.misuse_case_count) AS misuse_case_count,
        SUM(f.misuse_amount) AS misuse_amount
    FROM datamart.fact_disbursement_monthly f
    JOIN datamart.dim_date d ON d.date_sk = f.date_sk
    JOIN datamart.dim_loan_disbursement dd ON dd.disbursement_sk = f.disbursement_sk
    WHERE d.calendar_date >= date_trunc('month', CAST(:report_month AS date))
      AND d.calendar_date <= (date_trunc('month', CAST(:report_month AS date))
          + interval '1 month - 1 day')::date
      AND dd.disbursement_status = 'POSTED'
    GROUP BY f.contract_sk
),
filtered AS (
    SELECT
        b.branch_id, b.branch_name,
        c.customer_id, c.customer_code, c.customer_name, c.customer_type,
        dc.loan_contract_id, dc.contract_no,
        p.loan_product_id, p.product_name,
        da.ending_principal_balance,
        cp.allocated_collateral_value,
        CASE WHEN da.ending_principal_balance > 0
             THEN cp.allocated_collateral_value / da.ending_principal_balance
             ELSE NULL END AS coverage_ratio,
        cp.monthly_monitoring_count,
        cp.last_monitoring_date,
        cp.days_since_last_monitoring,
        da.misuse_case_count,
        da.misuse_amount,
        CASE WHEN da.misuse_case_count > 0 THEN 'VIOLATION_FOUND' ELSE 'NORMAL' END AS misuse_status,
        CASE WHEN cp.monthly_monitoring_count > 0 THEN 'HAS_MONITORING' ELSE 'NO_MONITORING' END AS monitoring_status,
        dc.contract_sk
    FROM contract_period cp
    JOIN disbursement_contract_aggregates da ON da.contract_sk = cp.contract_sk
    JOIN datamart.dim_loan_contract dc ON dc.contract_sk = cp.contract_sk
    JOIN datamart.dim_customer c ON c.customer_sk = cp.customer_sk
    JOIN datamart.dim_branch b ON b.branch_sk = cp.branch_sk
    JOIN datamart.dim_loan_product p ON p.product_sk = cp.product_sk
    WHERE dc.contract_status = 'ACTIVE'
      AND (CAST(:branch_id AS integer) IS NULL OR b.branch_id = CAST(:branch_id AS integer))
      AND (CAST(:loan_product_id AS integer) IS NULL OR p.loan_product_id = CAST(:loan_product_id AS integer))
      AND (CAST(:customer_type AS varchar) IS NULL OR c.customer_type = CAST(:customer_type AS varchar))
      AND (
          CAST(:monitoring_status AS varchar) IS NULL
          OR (CAST(:monitoring_status AS varchar) = 'HAS_MONITORING' AND cp.monthly_monitoring_count > 0)
          OR (CAST(:monitoring_status AS varchar) = 'NO_MONITORING' AND cp.monthly_monitoring_count = 0)
      )
      AND (
          CAST(:misuse_status AS varchar) IS NULL
          OR (CAST(:misuse_status AS varchar) = 'VIOLATION_FOUND' AND da.misuse_case_count > 0)
          OR (CAST(:misuse_status AS varchar) = 'NORMAL' AND da.misuse_case_count = 0)
      )
      AND (
          CAST(:search AS text) IS NULL
          OR c.customer_code ILIKE CAST(:search AS text)
          OR c.customer_name ILIKE CAST(:search AS text)
          OR dc.contract_no ILIKE CAST(:search AS text)
      )
)
"""


BC05_BASE_SQL = """
WITH period_facts AS (
    SELECT f.*
    FROM datamart.fact_qtdnd_monthly f
    JOIN datamart.dim_date d ON d.date_sk = f.date_sk
    WHERE d.calendar_date >= date_trunc('month', CAST(:report_month AS date))
      AND d.calendar_date <= (date_trunc('month', CAST(:report_month AS date))
          + interval '1 month - 1 day')::date
),
coopbank_debt AS (
    SELECT f.customer_sk, SUM(f.ending_principal_balance) AS coopbank_outstanding
    FROM datamart.fact_disbursement_monthly f
    JOIN datamart.dim_date d ON d.date_sk = f.date_sk
    JOIN datamart.dim_loan_disbursement dd ON dd.disbursement_sk = f.disbursement_sk
    WHERE d.calendar_date >= date_trunc('month', CAST(:report_month AS date))
      AND d.calendar_date <= (date_trunc('month', CAST(:report_month AS date))
          + interval '1 month - 1 day')::date
      AND dd.disbursement_status = 'POSTED'
    GROUP BY f.customer_sk
),
branch_associations AS (
    SELECT DISTINCT f.customer_sk, b.branch_id, b.branch_name
    FROM datamart.fact_disbursement_monthly f
    JOIN datamart.dim_date d ON d.date_sk = f.date_sk
    JOIN datamart.dim_loan_disbursement dd ON dd.disbursement_sk = f.disbursement_sk
    JOIN datamart.dim_branch b ON b.branch_sk = f.branch_sk
    WHERE d.calendar_date >= date_trunc('month', CAST(:report_month AS date))
      AND d.calendar_date <= (date_trunc('month', CAST(:report_month AS date))
          + interval '1 month - 1 day')::date
      AND dd.disbursement_status = 'POSTED'
),
branch_summaries AS (
    SELECT
        customer_sk,
        COUNT(*) AS branch_count,
        CASE WHEN COUNT(*) = 1 THEN MAX(branch_id) ELSE NULL END AS branch_id,
        CASE WHEN COUNT(*) = 1 THEN MAX(branch_name) ELSE NULL END AS branch_name
    FROM branch_associations
    GROUP BY customer_sk
),
filtered AS (
    SELECT
        bs.branch_id, bs.branch_name, bs.branch_count,
        c.customer_id, c.customer_code, c.customer_name, c.qtdnd_code,
        COALESCE(cd.coopbank_outstanding, 0) AS coopbank_outstanding,
        f.qtdnd_total_outstanding_loan AS own_total_outstanding,
        f.qtdnd_overdue_loan_amount AS own_overdue_amount,
        f.qtdnd_npl_amount AS own_bad_debt_amount,
        CASE WHEN f.qtdnd_total_outstanding_loan > 0
             THEN f.qtdnd_npl_amount / f.qtdnd_total_outstanding_loan
             ELSE NULL END AS own_npl_ratio,
        f.capital_adequacy_ratio,
        f.internal_credit_rating,
        f.operating_status,
        s.intervention_status,
        f.reporting_compliance_status,
        f.actual_observation_date,
        f.customer_sk
    FROM period_facts f
    JOIN datamart.dim_customer c ON c.customer_sk = f.customer_sk
    LEFT JOIN LATERAL (
        SELECT snapshot.intervention_status
        FROM oltp.qtdnd_operation_snapshot snapshot
        WHERE snapshot.qtdnd_customer_id = c.customer_id
          AND snapshot.as_of_date = f.actual_observation_date
        ORDER BY snapshot.snapshot_id DESC
        LIMIT 1
    ) s ON TRUE
    LEFT JOIN coopbank_debt cd ON cd.customer_sk = f.customer_sk
    LEFT JOIN branch_summaries bs ON bs.customer_sk = f.customer_sk
    WHERE c.customer_type = 'QTDND'
      AND (
          CAST(:branch_id AS integer) IS NULL
          OR EXISTS (
              SELECT 1 FROM branch_associations ba
              WHERE ba.customer_sk = f.customer_sk
                AND ba.branch_id = CAST(:branch_id AS integer)
          )
      )
      AND (CAST(:qtdnd_customer_id AS integer) IS NULL OR c.customer_id = CAST(:qtdnd_customer_id AS integer))
      AND (CAST(:operating_status AS varchar) IS NULL OR f.operating_status = CAST(:operating_status AS varchar))
      AND (CAST(:credit_rating AS varchar) IS NULL OR f.internal_credit_rating = CAST(:credit_rating AS varchar))
      AND (CAST(:compliance_status AS varchar) IS NULL OR f.reporting_compliance_status = CAST(:compliance_status AS varchar))
      AND (
          CAST(:search AS text) IS NULL
          OR c.customer_code ILIKE CAST(:search AS text)
          OR c.customer_name ILIKE CAST(:search AS text)
          OR c.qtdnd_code ILIKE CAST(:search AS text)
      )
)
"""


BC02_SORT_EXPRESSIONS: dict[BC02SortBy, str] = {
    "customer_code": "customer_code",
    "customer_name": "customer_name",
    "contract_no": "contract_no",
    "debt_note_no": "debt_note_no",
    "branch_name": "branch_name",
    "product_name": "product_name",
    "ending_balance": "ending_balance",
    "debt_group_code": "debt_group_code",
    "bad_debt_amount": "bad_debt_amount",
    "overdue_principal_amount": "overdue_principal_amount",
    "dpd": "dpd",
}

BC03_SORT_EXPRESSIONS: dict[BC03SortBy, str] = {
    "customer_code": "customer_code",
    "customer_name": "customer_name",
    "contract_no": "contract_no",
    "debt_note_no": "debt_note_no",
    "branch_name": "branch_name",
    "product_name": "product_name",
    "cum_principal_due": "cum_principal_due",
    "cum_principal_paid": "cum_principal_paid",
    "unpaid_principal_due": "unpaid_principal_due",
    "cum_interest_due": "cum_interest_due",
    "cum_interest_paid": "cum_interest_paid",
    "unpaid_interest_due": "unpaid_interest_due",
    "current_maturity_date": "current_maturity_date",
    "days_to_maturity": "days_to_maturity",
    "restructure_count": "restructure_count",
}

BC04_SORT_EXPRESSIONS: dict[BC04SortBy, str] = {
    "customer_code": "customer_code",
    "customer_name": "customer_name",
    "contract_no": "contract_no",
    "branch_name": "branch_name",
    "product_name": "product_name",
    "ending_principal_balance": "ending_principal_balance",
    "allocated_collateral_value": "allocated_collateral_value",
    "coverage_ratio": "coverage_ratio",
    "monthly_monitoring_count": "monthly_monitoring_count",
    "last_monitoring_date": "last_monitoring_date",
    "days_since_last_monitoring": "days_since_last_monitoring",
    "misuse_case_count": "misuse_case_count",
    "misuse_amount": "misuse_amount",
}

BC05_SORT_EXPRESSIONS: dict[BC05SortBy, str] = {
    "customer_code": "customer_code",
    "customer_name": "customer_name",
    "qtdnd_code": "qtdnd_code",
    "branch_name": "branch_name",
    "coopbank_outstanding": "coopbank_outstanding",
    "own_total_outstanding": "own_total_outstanding",
    "own_overdue_amount": "own_overdue_amount",
    "own_bad_debt_amount": "own_bad_debt_amount",
    "own_npl_ratio": "own_npl_ratio",
    "capital_adequacy_ratio": "capital_adequacy_ratio",
    "internal_credit_rating": "internal_credit_rating",
    "actual_observation_date": "actual_observation_date",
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

    def list_bc02(
        self,
        db: Session,
        report_month: date,
        branch_id: int | None,
        loan_product_id: int | None,
        customer_type: BC01CustomerType | None,
        debt_group: int | None,
        dpd_min: int | None,
        dpd_max: int | None,
        search: str | None,
        page: int,
        page_size: int,
        sort_by: BC02SortBy,
        sort_direction: BC02SortDirection,
    ) -> BC02Response:
        params: dict[str, object] = {
            "report_month": report_month,
            "branch_id": branch_id,
            "loan_product_id": loan_product_id,
            "customer_type": customer_type,
            "debt_group": debt_group,
            "dpd_min": dpd_min,
            "dpd_max": dpd_max,
            "search": f"%{search}%" if search else None,
            "offset": (page - 1) * page_size,
            "limit": page_size,
        }
        summary = db.execute(text(f"""
            {BC02_BASE_SQL}
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(ending_balance), 0) AS ending_balance,
                   COALESCE(SUM(bad_debt_amount), 0) AS bad_debt_amount,
                   COALESCE(SUM(overdue_principal_amount), 0) AS overdue_principal_amount,
                   CASE WHEN SUM(ending_balance) > 0
                        THEN SUM(bad_debt_amount) / SUM(ending_balance) ELSE NULL END AS bad_debt_ratio,
                   CASE WHEN SUM(ending_balance) > 0
                        THEN SUM(overdue_principal_amount) / SUM(ending_balance) ELSE NULL END AS overdue_ratio
            FROM filtered
        """), params).mappings().one()
        order_expression = BC02_SORT_EXPRESSIONS[sort_by]
        direction = "ASC" if sort_direction == "asc" else "DESC"
        rows = db.execute(text(f"""
            {BC02_BASE_SQL}
            SELECT branch_id, branch_name, customer_id, customer_code, customer_name,
                   customer_type, loan_contract_id, contract_no, disbursement_id,
                   debt_note_no, loan_product_id, product_name, ending_balance,
                   debt_group_code, previous_debt_group_code, bad_debt_amount,
                   overdue_principal_amount, dpd
            FROM filtered
            ORDER BY {order_expression} {direction}, disbursement_sk ASC
            OFFSET :offset LIMIT :limit
        """), params).mappings().all()
        total = int(summary["total"])
        return BC02Response(
            items=[BC02Item(**dict(row)) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=(total + page_size - 1) // page_size if total else 0,
            totals=BC02Totals(
                ending_balance=summary["ending_balance"],
                bad_debt_amount=summary["bad_debt_amount"],
                overdue_principal_amount=summary["overdue_principal_amount"],
                bad_debt_ratio=summary["bad_debt_ratio"],
                overdue_ratio=summary["overdue_ratio"],
            ),
            period=BC02Period(report_month=report_month),
        )

    def list_bc03(
        self,
        db: Session,
        report_month: date,
        branch_id: int | None,
        loan_product_id: int | None,
        obligation_status: BC03ObligationStatus | None,
        restructure_status: BC03RestructureStatus | None,
        maturity_from: date | None,
        maturity_to: date | None,
        search: str | None,
        page: int,
        page_size: int,
        sort_by: BC03SortBy,
        sort_direction: BC03SortDirection,
    ) -> BC03Response:
        params: dict[str, object] = {
            "report_month": report_month,
            "branch_id": branch_id,
            "loan_product_id": loan_product_id,
            "obligation_status": obligation_status,
            "restructure_status": restructure_status,
            "maturity_from": maturity_from,
            "maturity_to": maturity_to,
            "search": f"%{search}%" if search else None,
            "offset": (page - 1) * page_size,
            "limit": page_size,
        }
        summary = db.execute(text(f"""
            {BC03_BASE_SQL}
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(cum_principal_due), 0) AS cum_principal_due,
                   COALESCE(SUM(cum_principal_paid), 0) AS cum_principal_paid,
                   COALESCE(SUM(unpaid_principal_due), 0) AS unpaid_principal_due,
                   COALESCE(SUM(cum_interest_due), 0) AS cum_interest_due,
                   COALESCE(SUM(cum_interest_paid), 0) AS cum_interest_paid,
                   COALESCE(SUM(unpaid_interest_due), 0) AS unpaid_interest_due
            FROM filtered
        """), params).mappings().one()
        order_expression = BC03_SORT_EXPRESSIONS[sort_by]
        direction = "ASC" if sort_direction == "asc" else "DESC"
        rows = db.execute(text(f"""
            {BC03_BASE_SQL}
            SELECT branch_id, branch_name, customer_id, customer_code, customer_name,
                   loan_contract_id, contract_no, disbursement_id, debt_note_no,
                   loan_product_id, product_name, cum_principal_due,
                   cum_principal_paid, unpaid_principal_due, cum_interest_due,
                   cum_interest_paid, unpaid_interest_due, current_maturity_date,
                   days_to_maturity, restructure_count
            FROM filtered
            ORDER BY {order_expression} {direction}, disbursement_sk ASC
            OFFSET :offset LIMIT :limit
        """), params).mappings().all()
        total = int(summary["total"])
        return BC03Response(
            items=[BC03Item(**dict(row)) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=(total + page_size - 1) // page_size if total else 0,
            totals=BC03Totals(
                cum_principal_due=summary["cum_principal_due"],
                cum_principal_paid=summary["cum_principal_paid"],
                unpaid_principal_due=summary["unpaid_principal_due"],
                cum_interest_due=summary["cum_interest_due"],
                cum_interest_paid=summary["cum_interest_paid"],
                unpaid_interest_due=summary["unpaid_interest_due"],
            ),
            period=BC03Period(report_month=report_month),
        )

    def list_bc04(
        self,
        db: Session,
        report_month: date,
        branch_id: int | None,
        loan_product_id: int | None,
        customer_type: BC01CustomerType | None,
        monitoring_status: BC04MonitoringStatus | None,
        misuse_status: BC04MisuseStatus | None,
        search: str | None,
        page: int,
        page_size: int,
        sort_by: BC04SortBy,
        sort_direction: BC04SortDirection,
    ) -> BC04Response:
        params: dict[str, object] = {
            "report_month": report_month,
            "branch_id": branch_id,
            "loan_product_id": loan_product_id,
            "customer_type": customer_type,
            "monitoring_status": monitoring_status,
            "misuse_status": misuse_status,
            "search": f"%{search}%" if search else None,
            "offset": (page - 1) * page_size,
            "limit": page_size,
        }
        summary = db.execute(text(f"""
            {BC04_BASE_SQL}
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(ending_principal_balance), 0) AS ending_principal_balance,
                   COALESCE(SUM(allocated_collateral_value), 0) AS allocated_collateral_value,
                   COALESCE(SUM(monthly_monitoring_count), 0) AS monthly_monitoring_count,
                   COALESCE(SUM(misuse_amount), 0) AS misuse_amount,
                   CASE WHEN SUM(ending_principal_balance) > 0
                        THEN SUM(allocated_collateral_value) / SUM(ending_principal_balance)
                        ELSE NULL END AS coverage_ratio
            FROM filtered
        """), params).mappings().one()
        order_expression = BC04_SORT_EXPRESSIONS[sort_by]
        direction = "ASC" if sort_direction == "asc" else "DESC"
        rows = db.execute(text(f"""
            {BC04_BASE_SQL}
            SELECT branch_id, branch_name, customer_id, customer_code, customer_name,
                   customer_type, loan_contract_id, contract_no, loan_product_id,
                   product_name, ending_principal_balance, allocated_collateral_value,
                   coverage_ratio, monthly_monitoring_count, last_monitoring_date,
                   days_since_last_monitoring, misuse_case_count, misuse_amount
            FROM filtered
            ORDER BY {order_expression} {direction}, contract_sk ASC
            OFFSET :offset LIMIT :limit
        """), params).mappings().all()
        total = int(summary["total"])
        return BC04Response(
            items=[BC04Item(**dict(row)) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=(total + page_size - 1) // page_size if total else 0,
            totals=BC04Totals(
                ending_principal_balance=summary["ending_principal_balance"],
                allocated_collateral_value=summary["allocated_collateral_value"],
                coverage_ratio=summary["coverage_ratio"],
                monthly_monitoring_count=summary["monthly_monitoring_count"],
                misuse_amount=summary["misuse_amount"],
            ),
            period=BC04Period(report_month=report_month),
        )

    def list_bc05(
        self,
        db: Session,
        report_month: date,
        branch_id: int | None,
        qtdnd_customer_id: int | None,
        operating_status: str | None,
        credit_rating: str | None,
        compliance_status: str | None,
        search: str | None,
        page: int,
        page_size: int,
        sort_by: BC05SortBy,
        sort_direction: BC05SortDirection,
    ) -> BC05Response:
        params: dict[str, object] = {
            "report_month": report_month,
            "branch_id": branch_id,
            "qtdnd_customer_id": qtdnd_customer_id,
            "operating_status": operating_status,
            "credit_rating": credit_rating,
            "compliance_status": compliance_status,
            "search": f"%{search}%" if search else None,
            "offset": (page - 1) * page_size,
            "limit": page_size,
        }
        summary = db.execute(text(f"""
            {BC05_BASE_SQL}
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(coopbank_outstanding), 0) AS coopbank_outstanding,
                   SUM(own_total_outstanding) AS own_total_outstanding,
                   SUM(own_overdue_amount) AS own_overdue_amount,
                   SUM(own_bad_debt_amount) AS own_bad_debt_amount,
                   CASE WHEN SUM(own_total_outstanding) > 0
                        THEN SUM(own_bad_debt_amount) / SUM(own_total_outstanding)
                        ELSE NULL END AS own_npl_ratio
            FROM filtered
        """), params).mappings().one()
        order_expression = BC05_SORT_EXPRESSIONS[sort_by]
        direction = "ASC" if sort_direction == "asc" else "DESC"
        rows = db.execute(text(f"""
            {BC05_BASE_SQL}
            SELECT branch_id, branch_name, branch_count, customer_id, customer_code,
                   customer_name, qtdnd_code, coopbank_outstanding,
                   own_total_outstanding, own_overdue_amount, own_bad_debt_amount,
                   own_npl_ratio, capital_adequacy_ratio, internal_credit_rating,
                   operating_status, intervention_status, reporting_compliance_status,
                   actual_observation_date
            FROM filtered
            ORDER BY {order_expression} {direction}, customer_sk ASC
            OFFSET :offset LIMIT :limit
        """), params).mappings().all()
        total = int(summary["total"])
        return BC05Response(
            items=[BC05Item(**dict(row)) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=(total + page_size - 1) // page_size if total else 0,
            totals=BC05Totals(
                coopbank_outstanding=summary["coopbank_outstanding"],
                own_total_outstanding=summary["own_total_outstanding"],
                own_overdue_amount=summary["own_overdue_amount"],
                own_bad_debt_amount=summary["own_bad_debt_amount"],
                own_npl_ratio=summary["own_npl_ratio"],
            ),
            period=BC05Period(report_month=report_month),
        )

    def filter_options_bc02(self, db: Session) -> BC02FilterOptions:
        branches = db.execute(text("""
            SELECT branch_id, branch_name AS label FROM datamart.dim_branch ORDER BY branch_name
        """)).mappings().all()
        products = db.execute(text("""
            SELECT loan_product_id, product_name AS label FROM datamart.dim_loan_product
            WHERE product_status = 'ACTIVE' ORDER BY product_name
        """)).mappings().all()
        customer_types = db.execute(text("""
            SELECT DISTINCT customer_type AS value FROM datamart.dim_customer ORDER BY customer_type
        """)).mappings().all()
        debt_groups = db.execute(text("""
            SELECT debt_group_code AS value, debt_group_name AS label
            FROM datamart.dim_debt_group ORDER BY debt_group_code
        """)).mappings().all()
        period = db.execute(text("""
            SELECT date_trunc('month', MIN(d.calendar_date))::date AS from_month,
                   date_trunc('month', MAX(d.calendar_date))::date AS to_month
            FROM datamart.fact_disbursement_monthly f
            JOIN datamart.dim_date d ON d.date_sk = f.date_sk
        """)).mappings().one()
        return BC02FilterOptions(
            branches=[FilterOption(value=str(r["branch_id"]), label=r["label"]) for r in branches],
            loan_products=[FilterOption(value=str(r["loan_product_id"]), label=r["label"]) for r in products],
            customer_types=[
                FilterOption(value=r["value"], label={
                    "INDIVIDUAL": "Cá nhân",
                    "CORPORATE": "Doanh nghiệp",
                    "QTDND": "QTDND",
                }.get(r["value"], r["value"]))
                for r in customer_types
            ],
            debt_groups=[FilterOption(value=str(r["value"]), label=r["label"]) for r in debt_groups],
            period=BC01AvailablePeriod(from_month=period["from_month"], to_month=period["to_month"]),
        )

    def filter_options_bc03(self, db: Session) -> BC03FilterOptions:
        branches = db.execute(text("""
            SELECT branch_id, branch_name AS label FROM datamart.dim_branch ORDER BY branch_name
        """)).mappings().all()
        products = db.execute(text("""
            SELECT loan_product_id, product_name AS label FROM datamart.dim_loan_product
            WHERE product_status = 'ACTIVE' ORDER BY product_name
        """)).mappings().all()
        period = db.execute(text("""
            SELECT date_trunc('month', MIN(d.calendar_date))::date AS from_month,
                   date_trunc('month', MAX(d.calendar_date))::date AS to_month
            FROM datamart.fact_disbursement_monthly f
            JOIN datamart.dim_date d ON d.date_sk = f.date_sk
        """)).mappings().one()
        return BC03FilterOptions(
            branches=[FilterOption(value=str(r["branch_id"]), label=r["label"]) for r in branches],
            loan_products=[FilterOption(value=str(r["loan_product_id"]), label=r["label"]) for r in products],
            period=BC01AvailablePeriod(from_month=period["from_month"], to_month=period["to_month"]),
        )

    def filter_options_bc04(self, db: Session) -> BC04FilterOptions:
        branches = db.execute(text("""
            SELECT branch_id, branch_name AS label FROM datamart.dim_branch ORDER BY branch_name
        """)).mappings().all()
        products = db.execute(text("""
            SELECT loan_product_id, product_name AS label FROM datamart.dim_loan_product
            WHERE product_status = 'ACTIVE' ORDER BY product_name
        """)).mappings().all()
        customer_types = db.execute(text("""
            SELECT DISTINCT customer_type AS value FROM datamart.dim_customer ORDER BY customer_type
        """)).mappings().all()
        period = db.execute(text("""
            SELECT date_trunc('month', MIN(d.calendar_date))::date AS from_month,
                   date_trunc('month', MAX(d.calendar_date))::date AS to_month
            FROM datamart.fact_contract_monthly f
            JOIN datamart.dim_date d ON d.date_sk = f.date_sk
        """)).mappings().one()
        return BC04FilterOptions(
            branches=[FilterOption(value=str(r["branch_id"]), label=r["label"]) for r in branches],
            loan_products=[FilterOption(value=str(r["loan_product_id"]), label=r["label"]) for r in products],
            customer_types=[
                FilterOption(value=r["value"], label={
                    "INDIVIDUAL": "Cá nhân",
                    "CORPORATE": "Doanh nghiệp",
                    "QTDND": "QTDND",
                }.get(r["value"], r["value"]))
                for r in customer_types
            ],
            period=BC01AvailablePeriod(from_month=period["from_month"], to_month=period["to_month"]),
        )

    def filter_options_bc05(self, db: Session) -> BC05FilterOptions:
        branches = db.execute(text("""
            SELECT branch_id, branch_name AS label FROM datamart.dim_branch ORDER BY branch_name
        """)).mappings().all()
        qtdnds = db.execute(text("""
            SELECT customer_id, customer_name AS label
            FROM datamart.dim_customer
            WHERE customer_type = 'QTDND'
            ORDER BY customer_name
        """)).mappings().all()
        operating_statuses = db.execute(text("""
            SELECT DISTINCT operating_status AS value
            FROM datamart.fact_qtdnd_monthly
            WHERE operating_status IS NOT NULL ORDER BY operating_status
        """)).mappings().all()
        ratings = db.execute(text("""
            SELECT DISTINCT internal_credit_rating AS value
            FROM datamart.fact_qtdnd_monthly
            WHERE internal_credit_rating IS NOT NULL ORDER BY internal_credit_rating
        """)).mappings().all()
        compliance = db.execute(text("""
            SELECT DISTINCT reporting_compliance_status AS value
            FROM datamart.fact_qtdnd_monthly
            WHERE reporting_compliance_status IS NOT NULL
            ORDER BY reporting_compliance_status
        """)).mappings().all()
        period = db.execute(text("""
            SELECT date_trunc('month', MIN(d.calendar_date))::date AS from_month,
                   date_trunc('month', MAX(d.calendar_date))::date AS to_month
            FROM datamart.fact_qtdnd_monthly f
            JOIN datamart.dim_date d ON d.date_sk = f.date_sk
        """)).mappings().one()
        return BC05FilterOptions(
            branches=[FilterOption(value=str(r["branch_id"]), label=r["label"]) for r in branches],
            qtdnds=[FilterOption(value=str(r["customer_id"]), label=r["label"]) for r in qtdnds],
            operating_statuses=[FilterOption(value=r["value"], label=r["value"]) for r in operating_statuses],
            credit_ratings=[FilterOption(value=r["value"], label=r["value"]) for r in ratings],
            compliance_statuses=[FilterOption(value=r["value"], label=r["value"]) for r in compliance],
            period=BC01AvailablePeriod(from_month=period["from_month"], to_month=period["to_month"]),
        )
