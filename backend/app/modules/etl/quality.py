from calendar import monthrange
from datetime import date
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.modules.etl.repository import EtlRunRepository
from app.modules.etl.schemas import CheckStatus, QualityStatus


class QualityCheck:
    def __init__(
        self,
        check_code: str,
        period_end: date,
        target_object: str,
        status: CheckStatus,
        expected_value: str | None,
        actual_value: str | None,
        message: str,
    ) -> None:
        self.check_code = check_code
        self.period_end = period_end
        self.target_object = target_object
        self.status = status
        self.expected_value = expected_value
        self.actual_value = actual_value
        self.message = message


def periods_between(first_month_end: date, last_month_end: date) -> list[date]:
    periods: list[date] = []
    year, month = first_month_end.year, first_month_end.month
    while (year, month) <= (last_month_end.year, last_month_end.month):
        periods.append(date(year, month, monthrange(year, month)[1]))
        month += 1
        if month == 13:
            year += 1
            month = 1
    return periods


class EtlQualityService:
    def __init__(
        self,
        engine: Engine,
        repository: EtlRunRepository,
    ) -> None:
        self._engine = engine
        self._repository = repository

    def run(
        self,
        run_id: UUID,
        first_month_end: date,
        last_month_end: date,
    ) -> QualityStatus:
        checks: list[QualityCheck] = []
        try:
            checks.extend(self._dimension_counts(first_month_end, last_month_end))
            for period_end in periods_between(first_month_end, last_month_end):
                checks.extend(self._fact_counts(period_end))
                checks.extend(self._duplicate_grains(period_end))
                checks.extend(self._foreign_key_checks(period_end))
                checks.extend(self._principal_reconciliation(period_end))
            checks.extend(self._period_counts(first_month_end, last_month_end))
        except SQLAlchemyError:
            checks.append(QualityCheck(
                check_code="QUALITY_CHECK_ERROR",
                period_end=last_month_end,
                target_object="etl",
                status="FAILED",
                expected_value=None,
                actual_value=None,
                message="Không thể hoàn tất kiểm tra chất lượng.",
            ))

        quality_status: QualityStatus = (
            "FAILED" if any(check.status == "FAILED" for check in checks)
            else "PASSED"
        )
        for check in checks:
            self._repository.insert_validation(
                run_id=run_id,
                check_code=check.check_code,
                period_end=check.period_end,
                target_object=check.target_object,
                severity="ERROR",
                status=check.status,
                expected_value=check.expected_value,
                actual_value=check.actual_value,
                message=check.message,
            )
        self._repository.update_quality(run_id, quality_status)
        return quality_status

    def _dimension_counts(
        self,
        first_month_end: date,
        last_month_end: date,
    ) -> list[QualityCheck]:
        first_day = first_month_end.replace(day=1)
        with self._engine.begin() as connection:
            rows = connection.execute(
                text("""
                    SELECT target_object, expected_count, actual_count
                    FROM (
                        SELECT 'datamart.dim_customer' AS target_object,
                               (SELECT COUNT(*) FROM oltp.customer) AS expected_count,
                               (SELECT COUNT(*) FROM datamart.dim_customer) AS actual_count
                        UNION ALL
                        SELECT 'datamart.dim_branch',
                               (SELECT COUNT(*) FROM oltp.branch),
                               (SELECT COUNT(*) FROM datamart.dim_branch)
                        UNION ALL
                        SELECT 'datamart.dim_loan_product',
                               (SELECT COUNT(*) FROM oltp.loan_product),
                               (SELECT COUNT(*) FROM datamart.dim_loan_product)
                        UNION ALL
                        SELECT 'datamart.dim_loan_contract',
                               (SELECT COUNT(*) FROM oltp.loan_contract),
                               (SELECT COUNT(*) FROM datamart.dim_loan_contract)
                        UNION ALL
                        SELECT 'datamart.dim_loan_disbursement',
                               (SELECT COUNT(*) FROM oltp.loan_disbursement),
                               (SELECT COUNT(*) FROM datamart.dim_loan_disbursement)
                        UNION ALL
                        SELECT 'datamart.dim_debt_group',
                               5,
                               (SELECT COUNT(*) FROM datamart.dim_debt_group)
                        UNION ALL
                        SELECT 'datamart.dim_date',
                               (:last_month_end - :first_day + 1),
                               (SELECT COUNT(*) FROM datamart.dim_date
                                WHERE calendar_date BETWEEN :first_day
                                  AND :last_month_end)
                    ) q
                """),
                {
                    "first_day": first_day,
                    "last_month_end": last_month_end,
                },
            ).mappings().all()
        return [
            QualityCheck(
                check_code="DIM_ROW_COUNTS",
                period_end=last_month_end,
                target_object=row["target_object"],
                status="PASSED" if row["expected_count"] == row["actual_count"] else "FAILED",
                expected_value=str(row["expected_count"]),
                actual_value=str(row["actual_count"]),
                message="Số dòng Dimension khớp." if row["expected_count"] == row["actual_count"]
                else "Số dòng Dimension không khớp.",
            )
            for row in rows
        ]

    def _fact_counts(self, period_end: date) -> list[QualityCheck]:
        with self._engine.begin() as connection:
            rows = connection.execute(
                text("""
                    SELECT target_object, expected_count, actual_count
                    FROM (
                        SELECT 'datamart.fact_disbursement_monthly' AS target_object,
                               (SELECT COUNT(*) FROM oltp.loan_disbursement d
                                JOIN oltp.loan_contract c
                                  ON c.loan_contract_id=d.loan_contract_id
                                WHERE d.disbursement_status='POSTED'
                                  AND c.contract_status='ACTIVE'
                                  AND d.disbursement_date<=:period_end) AS expected_count,
                               (SELECT COUNT(*) FROM datamart.fact_disbursement_monthly
                                WHERE date_sk=TO_CHAR(:period_end,'YYYYMMDD')::INTEGER)
                                  AS actual_count
                        UNION ALL
                        SELECT 'datamart.fact_contract_monthly',
                               (SELECT COUNT(*) FROM oltp.loan_contract c
                                WHERE c.contract_status='ACTIVE'
                                  AND EXISTS (
                                    SELECT 1 FROM oltp.loan_disbursement d
                                    WHERE d.loan_contract_id=c.loan_contract_id
                                      AND d.disbursement_status='POSTED'
                                      AND d.disbursement_date<=:period_end)),
                               (SELECT COUNT(*) FROM datamart.fact_contract_monthly
                                WHERE date_sk=TO_CHAR(:period_end,'YYYYMMDD')::INTEGER)
                        UNION ALL
                        SELECT 'datamart.fact_qtdnd_monthly',
                               (SELECT COUNT(*) FROM oltp.qtdnd_customer q
                                WHERE EXISTS (
                                  SELECT 1 FROM oltp.qtdnd_operation_snapshot s
                                  WHERE s.qtdnd_customer_id=q.customer_id
                                    AND s.as_of_date<=:period_end)),
                               (SELECT COUNT(*) FROM datamart.fact_qtdnd_monthly
                                WHERE date_sk=TO_CHAR(:period_end,'YYYYMMDD')::INTEGER)
                    ) q
                """),
                {"period_end": period_end},
            ).mappings().all()
        return [
            QualityCheck(
                check_code="FACT_ROW_COUNTS",
                period_end=period_end,
                target_object=row["target_object"],
                status="PASSED" if row["expected_count"] == row["actual_count"] else "FAILED",
                expected_value=str(row["expected_count"]),
                actual_value=str(row["actual_count"]),
                message="Số dòng Fact khớp." if row["expected_count"] == row["actual_count"]
                else "Số dòng Fact không khớp.",
            )
            for row in rows
        ]

    def _duplicate_grains(self, period_end: date) -> list[QualityCheck]:
        with self._engine.begin() as connection:
            rows = connection.execute(
                text("""
                    SELECT 'datamart.fact_disbursement_monthly' AS target_object,
                           (SELECT COUNT(*) FROM (
                             SELECT date_sk, disbursement_sk
                             FROM datamart.fact_disbursement_monthly
                             WHERE date_sk=TO_CHAR(:period_end,'YYYYMMDD')::INTEGER
                             GROUP BY date_sk, disbursement_sk
                             HAVING COUNT(*)>1
                           ) q) AS duplicate_count
                    UNION ALL
                    SELECT 'datamart.fact_contract_monthly',
                           (SELECT COUNT(*) FROM (
                             SELECT date_sk, contract_sk
                             FROM datamart.fact_contract_monthly
                             WHERE date_sk=TO_CHAR(:period_end,'YYYYMMDD')::INTEGER
                             GROUP BY date_sk, contract_sk
                             HAVING COUNT(*)>1
                           ) q)
                    UNION ALL
                    SELECT 'datamart.fact_qtdnd_monthly',
                           (SELECT COUNT(*) FROM (
                             SELECT date_sk, customer_sk
                             FROM datamart.fact_qtdnd_monthly
                             WHERE date_sk=TO_CHAR(:period_end,'YYYYMMDD')::INTEGER
                             GROUP BY date_sk, customer_sk
                             HAVING COUNT(*)>1
                           ) q)
                """),
                {"period_end": period_end},
            ).mappings().all()
        return [
            QualityCheck(
                check_code="FACT_GRAIN_DUPLICATES",
                period_end=period_end,
                target_object=row["target_object"],
                status="PASSED" if row["duplicate_count"] == 0 else "FAILED",
                expected_value="0",
                actual_value=str(row["duplicate_count"]),
                message="Không có trùng khóa grain." if row["duplicate_count"] == 0
                else "Có trùng khóa grain.",
            )
            for row in rows
        ]

    def _foreign_key_checks(self, period_end: date) -> list[QualityCheck]:
        with self._engine.begin() as connection:
            rows = connection.execute(
                text("""
                    SELECT 'datamart.fact_disbursement_monthly' AS target_object,
                           (SELECT COUNT(*) FROM datamart.fact_disbursement_monthly f
                            WHERE f.date_sk=TO_CHAR(:period_end,'YYYYMMDD')::INTEGER
                              AND (
                                NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_date d
                                  WHERE d.date_sk=f.date_sk
                                )
                                OR NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_loan_disbursement dd
                                  WHERE dd.disbursement_sk=f.disbursement_sk
                                )
                                OR NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_loan_contract dc
                                  WHERE dc.contract_sk=f.contract_sk
                                )
                                OR NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_customer dc
                                  WHERE dc.customer_sk=f.customer_sk
                                )
                                OR NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_branch db
                                  WHERE db.branch_sk=f.branch_sk
                                )
                                OR NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_loan_product dp
                                  WHERE dp.product_sk=f.product_sk
                                )
                                OR NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_debt_group dg
                                  WHERE dg.debt_group_sk=f.debt_group_sk
                                )
                              )) AS missing_count
                    UNION ALL
                    SELECT 'datamart.fact_contract_monthly',
                           (SELECT COUNT(*) FROM datamart.fact_contract_monthly f
                            WHERE f.date_sk=TO_CHAR(:period_end,'YYYYMMDD')::INTEGER
                              AND (
                                NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_date d
                                  WHERE d.date_sk=f.date_sk
                                )
                                OR NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_loan_contract dc
                                  WHERE dc.contract_sk=f.contract_sk
                                )
                                OR NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_customer dc
                                  WHERE dc.customer_sk=f.customer_sk
                                )
                                OR NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_branch db
                                  WHERE db.branch_sk=f.branch_sk
                                )
                                OR NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_loan_product dp
                                  WHERE dp.product_sk=f.product_sk
                                )
                              ))
                    UNION ALL
                    SELECT 'datamart.fact_qtdnd_monthly',
                           (SELECT COUNT(*) FROM datamart.fact_qtdnd_monthly f
                            WHERE f.date_sk=TO_CHAR(:period_end,'YYYYMMDD')::INTEGER
                              AND (
                                NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_date d
                                  WHERE d.date_sk=f.date_sk
                                )
                                OR NOT EXISTS (
                                  SELECT 1 FROM datamart.dim_customer dc
                                  WHERE dc.customer_sk=f.customer_sk
                                )
                              ))
                """),
                {"period_end": period_end},
            ).mappings().all()
        return [
            QualityCheck(
                check_code="FACT_FOREIGN_KEYS",
                period_end=period_end,
                target_object=row["target_object"],
                status="PASSED" if row["missing_count"] == 0 else "FAILED",
                expected_value="0",
                actual_value=str(row["missing_count"]),
                message="Khóa ngoại Fact hợp lệ." if row["missing_count"] == 0
                else "Có khóa ngoại Fact bị thiếu.",
            )
            for row in rows
        ]

    def _principal_reconciliation(self, period_end: date) -> list[QualityCheck]:
        with self._engine.begin() as connection:
            mismatch_count = connection.execute(
                text("""
                    WITH oltp_balance AS (
                        SELECT d.disbursement_id,
                               d.disbursement_amount -
                               COALESCE(SUM(a.allocated_amount)
                                 FILTER (WHERE a.allocation_type='PRINCIPAL'),0)
                                 AS ending_balance
                        FROM oltp.loan_disbursement d
                        JOIN oltp.loan_contract c
                          ON c.loan_contract_id=d.loan_contract_id
                        LEFT JOIN oltp.loan_transaction t
                          ON t.disbursement_id=d.disbursement_id
                         AND t.transaction_date<=:period_end
                        LEFT JOIN oltp.loan_transaction_allocation a
                          ON a.loan_transaction_id=t.loan_transaction_id
                        WHERE d.disbursement_status='POSTED'
                          AND c.contract_status='ACTIVE'
                          AND d.disbursement_date<=:period_end
                        GROUP BY d.disbursement_id,d.disbursement_amount
                    ),
                    fact_balance AS (
                        SELECT dd.disbursement_id,
                               f.ending_principal_balance
                        FROM datamart.fact_disbursement_monthly f
                        JOIN datamart.dim_loan_disbursement dd
                          ON dd.disbursement_sk=f.disbursement_sk
                        WHERE f.date_sk=TO_CHAR(:period_end,'YYYYMMDD')::INTEGER
                    )
                    SELECT COUNT(*)
                    FROM oltp_balance o
                    FULL JOIN fact_balance f ON f.disbursement_id=o.disbursement_id
                    WHERE o.ending_balance IS DISTINCT FROM f.ending_principal_balance
                """),
                {"period_end": period_end},
            ).scalar_one()
        mismatch = int(mismatch_count)
        return [QualityCheck(
            check_code="PRINCIPAL_RECONCILIATION",
            period_end=period_end,
            target_object="datamart.fact_disbursement_monthly",
            status="PASSED" if mismatch == 0 else "FAILED",
            expected_value="0",
            actual_value=str(mismatch),
            message="Dư nợ gốc OLTP và Data Mart khớp." if mismatch == 0
            else "Dư nợ gốc OLTP và Data Mart lệch.",
        )]

    def _period_counts(
        self,
        first_month_end: date,
        last_month_end: date,
    ) -> list[QualityCheck]:
        with self._engine.begin() as connection:
            rows = connection.execute(
                text("""
                    SELECT 'datamart.fact_disbursement_monthly' AS target_object,
                           (SELECT COUNT(DISTINCT date_sk)
                            FROM datamart.fact_disbursement_monthly
                            WHERE date_sk BETWEEN TO_CHAR(:first,'YYYYMMDD')::INTEGER
                              AND TO_CHAR(:last,'YYYYMMDD')::INTEGER) AS actual_count,
                           (SELECT COUNT(*) FROM (
                             SELECT period_end
                             FROM generate_series(
                                date_trunc('month', CAST(:first AS date)),
                                date_trunc('month', CAST(:last AS date)),
                                INTERVAL '1 month'
                             ) AS period(period_end)
                             WHERE EXISTS (
                               SELECT 1 FROM oltp.loan_disbursement d
                               JOIN oltp.loan_contract c
                                 ON c.loan_contract_id=d.loan_contract_id
                               WHERE d.disbursement_status='POSTED'
                                 AND c.contract_status='ACTIVE'
                                 AND d.disbursement_date<=(
                                   (period_end + INTERVAL '1 month'
                                    - INTERVAL '1 day')::date
                                 )
                             )
                           ) q) AS expected_count
                    UNION ALL
                    SELECT 'datamart.fact_contract_monthly',
                           (SELECT COUNT(DISTINCT date_sk)
                            FROM datamart.fact_contract_monthly
                            WHERE date_sk BETWEEN TO_CHAR(:first,'YYYYMMDD')::INTEGER
                              AND TO_CHAR(:last,'YYYYMMDD')::INTEGER),
                           (SELECT COUNT(*) FROM (
                             SELECT period_end
                             FROM generate_series(
                                date_trunc('month', CAST(:first AS date)),
                                date_trunc('month', CAST(:last AS date)),
                                INTERVAL '1 month'
                             ) AS period(period_end)
                             WHERE EXISTS (
                               SELECT 1 FROM oltp.loan_contract c
                               WHERE c.contract_status='ACTIVE'
                                 AND EXISTS (
                                   SELECT 1 FROM oltp.loan_disbursement d
                                   WHERE d.loan_contract_id=c.loan_contract_id
                                     AND d.disbursement_status='POSTED'
                                     AND d.disbursement_date<=(
                                       (period_end + INTERVAL '1 month'
                                        - INTERVAL '1 day')::date
                                     )
                                 )
                             )
                           ) q)
                    UNION ALL
                    SELECT 'datamart.fact_qtdnd_monthly',
                           (SELECT COUNT(DISTINCT date_sk)
                            FROM datamart.fact_qtdnd_monthly
                            WHERE date_sk BETWEEN TO_CHAR(:first,'YYYYMMDD')::INTEGER
                              AND TO_CHAR(:last,'YYYYMMDD')::INTEGER),
                           (SELECT COUNT(*) FROM (
                             SELECT period_end
                             FROM generate_series(
                                date_trunc('month', CAST(:first AS date)),
                                date_trunc('month', CAST(:last AS date)),
                                INTERVAL '1 month'
                             ) AS period(period_end)
                             WHERE EXISTS (
                               SELECT 1 FROM oltp.qtdnd_customer q
                               WHERE EXISTS (
                                 SELECT 1 FROM oltp.qtdnd_operation_snapshot s
                                 WHERE s.qtdnd_customer_id=q.customer_id
                                   AND s.as_of_date<=(
                                     (period_end + INTERVAL '1 month'
                                      - INTERVAL '1 day')::date
                                   )
                               )
                             )
                           ) q)
                """),
                {"first": first_month_end, "last": last_month_end},
            ).mappings().all()
        return [
            QualityCheck(
                check_code="FACT_PERIOD_COUNTS",
                period_end=last_month_end,
                target_object=row["target_object"],
                status="PASSED" if row["actual_count"] == row["expected_count"] else "FAILED",
                expected_value=str(row["expected_count"]),
                actual_value=str(row["actual_count"]),
                message="Số kỳ Fact khớp."
                if row["actual_count"] == row["expected_count"]
                else "Số kỳ Fact không khớp.",
            )
            for row in rows
        ]
