import logging
from datetime import date
from time import monotonic
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.modules.etl.errors import (
    EtlAlreadyRunning,
    EtlConnectionError,
    EtlExecutionFailed,
)
from app.modules.etl.quality import EtlQualityService
from app.modules.etl.repository import EtlRunRepository
from app.modules.etl.schemas import EtlRunRequest

logger = logging.getLogger(__name__)


class EtlExecutionService:
    def __init__(
        self,
        engine: Engine,
        repository: EtlRunRepository,
        quality: EtlQualityService,
    ) -> None:
        self._engine = engine
        self._repository = repository
        self._quality = quality

    def execute(
        self,
        actor_id: str,
        request: EtlRunRequest,
        first_month_end: date,
        last_month_end: date,
    ) -> UUID:
        run_id = uuid4()
        self._repository.create_run(
            run_id=run_id,
            actor_id=actor_id,
            run_type=request.run_type,
            first_month_end=first_month_end,
            last_month_end=last_month_end,
        )
        self._repository.mark_running(run_id)
        started_monotonic = monotonic()
        connection = None
        acquired = False
        try:
            connection = self._engine.connect()
            acquired = connection.execute(
                text("SELECT pg_try_advisory_lock(:lock_key)"),
                {"lock_key": 726_001},
            ).scalar_one()
            if not acquired:
                raise EtlAlreadyRunning()
            try:
                with connection.begin() as transaction:
                    database_name = connection.execute(
                        text("SELECT current_database()")
                    ).scalar_one()
                    if database_name != "kltn_sim":
                        raise EtlExecutionFailed()
                    connection.execute(
                        text("""
                            CALL etl.load_all_months(
                                :first_month_end,
                                :last_month_end
                            )
                        """),
                        {
                            "first_month_end": first_month_end,
                            "last_month_end": last_month_end,
                        },
                    )
                    duration_ms = max(
                        0,
                        int((monotonic() - started_monotonic) * 1000),
                    )
                    self._repository.mark_success_on_connection(
                        connection,
                        run_id,
                        duration_ms,
                    )
                    transaction.commit()
            except EtlExecutionFailed:
                duration_ms = max(
                    0,
                    int((monotonic() - started_monotonic) * 1000),
                )
                self._repository.mark_failed(
                    run_id,
                    "ETL_EXECUTION_FAILED",
                    "ETL thất bại; dữ liệu đã được rollback.",
                    duration_ms,
                )
                raise
            except OperationalError:
                duration_ms = max(
                    0,
                    int((monotonic() - started_monotonic) * 1000),
                )
                self._repository.mark_failed(
                    run_id,
                    "ETL_CONNECTION_ERROR",
                    "Không thể kết nối tới cơ sở dữ liệu ETL.",
                    duration_ms,
                )
                raise EtlConnectionError()
            except SQLAlchemyError:
                duration_ms = max(
                    0,
                    int((monotonic() - started_monotonic) * 1000),
                )
                self._repository.mark_failed(
                    run_id,
                    "ETL_EXECUTION_FAILED",
                    "ETL thất bại; dữ liệu đã được rollback.",
                    duration_ms,
                )
                raise EtlExecutionFailed()

            try:
                self._quality.run(run_id, first_month_end, last_month_end)
            except SQLAlchemyError:
                try:
                    self._repository.update_quality(run_id, "FAILED")
                except SQLAlchemyError:
                    logger.warning("etl_quality_status_update_failed")
            return run_id
        except EtlAlreadyRunning:
            duration_ms = max(0, int((monotonic() - started_monotonic) * 1000))
            self._repository.mark_failed(
                run_id,
                "ETL_ALREADY_RUNNING",
                "Đang có phiên ETL khác chạy.",
                duration_ms,
            )
            raise
        except OperationalError:
            duration_ms = max(0, int((monotonic() - started_monotonic) * 1000))
            self._repository.mark_failed(
                run_id,
                "ETL_CONNECTION_ERROR",
                "Không thể kết nối tới cơ sở dữ liệu ETL.",
                duration_ms,
            )
            raise EtlConnectionError()
        finally:
            if connection is not None:
                try:
                    if acquired:
                        connection.execute(
                            text("SELECT pg_advisory_unlock(:lock_key)"),
                            {"lock_key": 726_001},
                        )
                except SQLAlchemyError:
                    logger.warning("etl_advisory_unlock_failed")
                finally:
                    connection.close()
