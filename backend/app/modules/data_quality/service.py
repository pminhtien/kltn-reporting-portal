from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.data_quality.schemas import (
    CheckStatus,
    DataQualityItem,
    DataQualityList,
    DataQualityOverview,
)


def _deviation(expected: str | None, actual: str | None) -> str | None:
    if expected is None or actual is None:
        return None
    try:
        return str(Decimal(actual) - Decimal(expected))
    except InvalidOperation:
        return None


class DataQualityService:
    def overview(self, db: Session) -> DataQualityOverview:
        counts = db.execute(
            text("""
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE status='PASSED') AS passed,
                    COUNT(*) FILTER (WHERE status='WARNING') AS warning,
                    COUNT(*) FILTER (WHERE status='FAILED') AS failed
                FROM etl.etl_run_validation
            """)
        ).mappings().one()
        latest = db.execute(
            text("""
                SELECT run_id::text AS run_id, quality_status, finished_at
                FROM etl.etl_run
                ORDER BY created_at DESC
                LIMIT 1
            """)
        ).mappings().one_or_none()
        rules = db.execute(
            text("""
                SELECT DISTINCT check_code
                FROM etl.etl_run_validation
                ORDER BY check_code
            """)
        ).scalars().all()
        tables = db.execute(
            text("""
                SELECT DISTINCT target_object
                FROM etl.etl_run_validation
                ORDER BY target_object
            """)
        ).scalars().all()
        return DataQualityOverview(
            total=int(counts["total"]),
            passed=int(counts["passed"]),
            warning=int(counts["warning"]),
            failed=int(counts["failed"]),
            latest_run_id=latest["run_id"] if latest is not None else None,
            latest_quality_status=latest["quality_status"] if latest is not None else None,
            latest_finished_at=latest["finished_at"] if latest is not None else None,
            rules=[str(rule) for rule in rules],
            tables=[str(table) for table in tables],
        )

    def list_results(
        self,
        db: Session,
        page: int,
        page_size: int,
        period_end: date | None,
        table_name: str | None,
        rule: str | None,
        status: CheckStatus | None,
    ) -> DataQualityList:
        filters = ["1=1"]
        params: dict[str, object] = {
            "offset": (page - 1) * page_size,
            "limit": page_size,
        }
        if period_end is not None:
            filters.append("period_end=:period_end")
            params["period_end"] = period_end
        if table_name is not None:
            filters.append("target_object=:table_name")
            params["table_name"] = table_name
        if rule is not None:
            filters.append("check_code=:rule")
            params["rule"] = rule
        if status is not None:
            filters.append("status=:status")
            params["status"] = status
        where_clause = " AND ".join(filters)
        total = db.execute(
            text(f"""
                SELECT COUNT(*) FROM etl.etl_run_validation
                WHERE {where_clause}
            """),
            params,
        ).scalar_one()
        rows = db.execute(
            text(f"""
                SELECT run_id::text AS run_id, check_code, period_end,
                       target_object, severity, status, expected_value,
                       actual_value, message, checked_at
                FROM etl.etl_run_validation
                WHERE {where_clause}
                ORDER BY checked_at DESC, period_end DESC,
                         target_object, check_code
                OFFSET :offset LIMIT :limit
            """),
            params,
        ).mappings().all()
        items = [
            DataQualityItem(
                run_id=row["run_id"],
                check_code=row["check_code"],
                period_end=row["period_end"],
                target_object=row["target_object"],
                severity=row["severity"],
                status=row["status"],
                expected_value=row["expected_value"],
                actual_value=row["actual_value"],
                deviation=_deviation(
                    row["expected_value"],
                    row["actual_value"],
                ),
                message=row["message"],
                checked_at=row["checked_at"],
            )
            for row in rows
        ]
        total_pages = (
            (int(total) + page_size - 1) // page_size
            if int(total) > 0 else 0
        )
        return DataQualityList(
            items=items,
            total=int(total),
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
