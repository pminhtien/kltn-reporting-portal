from datetime import date, datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from app.modules.etl.errors import EtlWrongDatabase

from app.modules.etl.schemas import (
    CheckStatus,
    QualityStatus,
    RunStatus,
    RunType,
    Severity,
)


class EtlRunRepository:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def _check_database(self, connection: Connection) -> None:
        database_name = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()
        if database_name != "kltn_sim":
            raise EtlWrongDatabase()

    def _write(self, statement: object, params: dict[str, object]) -> None:
        with self._engine.begin() as connection:
            self._check_database(connection)
            connection.execute(statement, params)

    def release_advisory_lock(
        self,
        connection: Connection,
        lock_key: int = 726_001,
    ) -> bool:
        try:
            unlocked = connection.execute(
                text("SELECT pg_advisory_unlock(:lock_key)"),
                {"lock_key": lock_key},
            ).scalar_one()
        except SQLAlchemyError:
            connection.invalidate()
            return False
        if unlocked is not True:
            connection.invalidate()
            return False
        return True

    def history_tables_exist(self) -> bool:
        with self._engine.begin() as connection:
            run_table = connection.execute(
                text("SELECT to_regclass('etl.etl_run')")
            ).scalar_one_or_none()
            validation_table = connection.execute(
                text("SELECT to_regclass('etl.etl_run_validation')")
            ).scalar_one_or_none()
        return run_table is not None and validation_table is not None

    def create_run(
        self,
        run_id: UUID,
        actor_id: str,
        run_type: RunType,
        first_month_end: date,
        last_month_end: date,
    ) -> None:
        self._write(
            text("""
                    INSERT INTO etl.etl_run (
                        run_id, actor_id, run_type, status,
                        first_month_end, last_month_end, procedure_name,
                        quality_status, created_at, updated_at
                    ) VALUES (
                        :run_id, :actor_id, :run_type, 'PENDING',
                        :first_month_end, :last_month_end,
                        'etl.load_all_months', 'NOT_CHECKED',
                        CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                    )
            """),
            {
                    "run_id": run_id,
                    "actor_id": actor_id,
                    "run_type": run_type,
                    "first_month_end": first_month_end,
                    "last_month_end": last_month_end,
            },
        )

    def mark_running(self, run_id: UUID) -> datetime:
        started_at = datetime.now(timezone.utc)
        self._write(
            text("""
                    UPDATE etl.etl_run
                    SET status='RUNNING', current_step='etl.load_all_months',
                        started_at=:started_at, updated_at=CURRENT_TIMESTAMP
                    WHERE run_id=:run_id
            """),
            {"run_id": run_id, "started_at": started_at},
        )
        return started_at

    def mark_success(self, run_id: UUID, duration_ms: int) -> None:
        self._write(
            text("""
                    UPDATE etl.etl_run
                    SET status='SUCCESS', current_step=NULL,
                        finished_at=CURRENT_TIMESTAMP,
                        duration_ms=:duration_ms,
                        updated_at=CURRENT_TIMESTAMP
                    WHERE run_id=:run_id
            """),
            {"run_id": run_id, "duration_ms": duration_ms},
        )

    def mark_success_on_connection(
        self,
        connection: Connection,
        run_id: UUID,
        duration_ms: int,
    ) -> None:
        self._check_database(connection)
        connection.execute(
            text("""
                UPDATE etl.etl_run
                SET status='SUCCESS', current_step=NULL,
                    finished_at=CURRENT_TIMESTAMP,
                    duration_ms=:duration_ms,
                    updated_at=CURRENT_TIMESTAMP
                WHERE run_id=:run_id
            """),
            {"run_id": run_id, "duration_ms": duration_ms},
        )

    def mark_failed(
        self,
        run_id: UUID,
        error_code: str,
        error_message: str,
        duration_ms: int,
    ) -> None:
        self._write(
            text("""
                    UPDATE etl.etl_run
                    SET status='FAILED', current_step=NULL,
                        finished_at=CURRENT_TIMESTAMP,
                        duration_ms=:duration_ms,
                        error_code=:error_code,
                        error_message=:error_message,
                        updated_at=CURRENT_TIMESTAMP
                    WHERE run_id=:run_id
            """),
            {
                    "run_id": run_id,
                    "duration_ms": duration_ms,
                    "error_code": error_code,
                    "error_message": error_message,
            },
        )

    def update_quality(self, run_id: UUID, quality_status: QualityStatus) -> None:
        self._write(
            text("""
                    UPDATE etl.etl_run
                    SET quality_status=:quality_status,
                        updated_at=CURRENT_TIMESTAMP
                    WHERE run_id=:run_id
            """),
            {"run_id": run_id, "quality_status": quality_status},
        )

    def insert_validation(
        self,
        run_id: UUID,
        check_code: str,
        period_end: date,
        target_object: str,
        severity: Severity,
        status: CheckStatus,
        expected_value: str | None,
        actual_value: str | None,
        message: str,
    ) -> None:
        self._write(
            text("""
                    INSERT INTO etl.etl_run_validation (
                        run_id, check_code, period_end, target_object,
                        severity, status, expected_value, actual_value,
                        message, checked_at
                    ) VALUES (
                        :run_id, :check_code, :period_end, :target_object,
                        :severity, :status, :expected_value, :actual_value,
                        :message, CURRENT_TIMESTAMP
                    )
                    ON CONFLICT (
                        run_id, check_code, period_end, target_object
                    ) DO UPDATE SET
                        severity=EXCLUDED.severity,
                        status=EXCLUDED.status,
                        expected_value=EXCLUDED.expected_value,
                        actual_value=EXCLUDED.actual_value,
                        message=EXCLUDED.message,
                        checked_at=CURRENT_TIMESTAMP
            """),
            {
                    "run_id": run_id,
                    "check_code": check_code,
                    "period_end": period_end,
                    "target_object": target_object,
                    "severity": severity,
                    "status": status,
                    "expected_value": expected_value,
                    "actual_value": actual_value,
                    "message": message,
            },
        )

    def reconcile_interrupted(self, timeout_minutes: int) -> int:
        connection = self._engine.connect()
        acquired = False
        try:
            with connection.begin():
                self._check_database(connection)
                acquired = connection.execute(
                    text("SELECT pg_try_advisory_lock(:lock_key)"),
                    {"lock_key": 726_001},
                ).scalar_one()
                if not acquired:
                    return 0
                result = connection.execute(
                    text("""
                        UPDATE etl.etl_run
                        SET status='FAILED',
                            error_code='BACKEND_INTERRUPTED',
                            error_message='Phiên ETL bị gián đoạn.',
                            finished_at=CURRENT_TIMESTAMP,
                            current_step=NULL,
                            updated_at=CURRENT_TIMESTAMP
                        WHERE status IN ('PENDING', 'RUNNING')
                          AND updated_at < CURRENT_TIMESTAMP
                              - (:timeout_minutes * INTERVAL '1 minute')
                        RETURNING run_id
                    """),
                    {"timeout_minutes": timeout_minutes},
                )
                updated = len(result.fetchall())
            return updated
        finally:
            if acquired:
                self.release_advisory_lock(connection)
            connection.close()

    def get_run(self, run_id: UUID) -> dict[str, Any] | None:
        with self._engine.begin() as connection:
            row = connection.execute(
                text("""
                    SELECT run_id::text AS run_id, actor_id, run_type, status,
                           first_month_end, last_month_end, procedure_name,
                           current_step, started_at, finished_at, duration_ms,
                           error_code, error_message, quality_status,
                           created_at, updated_at
                    FROM etl.etl_run
                    WHERE run_id=:run_id
                """),
                {"run_id": run_id},
            ).mappings().one_or_none()
        return dict(row) if row is not None else None

    def list_runs(
        self,
        page: int,
        page_size: int,
        status: RunStatus | None,
    ) -> tuple[list[dict[str, Any]], int]:
        status_clause = "AND status=:status" if status is not None else ""
        params: dict[str, object] = {
            "page_size": page_size,
            "offset": (page - 1) * page_size,
        }
        if status is not None:
            params["status"] = status
        with self._engine.begin() as connection:
            total = connection.execute(
                text(f"""
                    SELECT COUNT(*) FROM etl.etl_run
                    WHERE TRUE {status_clause}
                """),
                params,
            ).scalar_one()
            rows = connection.execute(
                text(f"""
                    SELECT run_id::text AS run_id, actor_id, run_type, status,
                           first_month_end, last_month_end, procedure_name,
                           current_step, started_at, finished_at, duration_ms,
                           error_code, error_message, quality_status, created_at
                    FROM etl.etl_run
                    WHERE TRUE {status_clause}
                    ORDER BY created_at DESC
                    LIMIT :page_size OFFSET :offset
                """),
                params,
            ).mappings().all()
        return [dict(row) for row in rows], int(total)

    def latest_run(self) -> dict[str, Any] | None:
        with self._engine.begin() as connection:
            row = connection.execute(
                text("""
                    SELECT run_id::text AS run_id, actor_id, run_type, status,
                           first_month_end, last_month_end, procedure_name,
                           current_step, started_at, finished_at, duration_ms,
                           error_code, error_message, quality_status, created_at
                    FROM etl.etl_run
                    ORDER BY created_at DESC
                    LIMIT 1
                """)
            ).mappings().one_or_none()
        return dict(row) if row is not None else None

    def validations(self, run_id: UUID) -> list[dict[str, Any]]:
        with self._engine.begin() as connection:
            rows = connection.execute(
                text("""
                    SELECT run_id::text AS run_id, check_code, period_end,
                           target_object, severity, status, expected_value,
                           actual_value, message, checked_at
                    FROM etl.etl_run_validation
                    WHERE run_id=:run_id
                    ORDER BY period_end, target_object, check_code
                """),
                {"run_id": run_id},
            ).mappings().all()
        return [dict(row) for row in rows]
