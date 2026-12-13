import logging
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings, get_settings
from app.core.database import (
    DatabaseNotConfigured,
    EtlDatabaseConfigurationError as CoreEtlDatabaseConfigurationError,
    get_etl_engine,
)
from app.modules.etl.errors import (
    EtlDatabaseConfigurationError,
    EtlExecutionFailed,
    EtlHistoryMissing,
    EtlObjectsMissing,
    EtlPreconditionFailed,
)
from app.modules.etl.execution import EtlExecutionService
from app.modules.etl.preconditions import (
    EtlPreconditionService,
    normalize_request,
)
from app.modules.etl.quality import EtlQualityService
from app.modules.etl.repository import EtlRunRepository
from app.modules.etl.schemas import (
    EtlOverview,
    EtlProcedureList,
    EtlRunDetail,
    EtlRunList,
    EtlRunRequest,
    EtlRunSummary,
    EtlRunValidationResponse,
    EtlValidateResponse,
    RunStatus,
)

logger = logging.getLogger(__name__)


class EtlService:
    def __init__(
        self,
        engine: Engine,
        settings: Settings,
    ) -> None:
        self._engine = engine
        self._settings = settings
        self._repository = EtlRunRepository(engine)
        self._preconditions = EtlPreconditionService(engine, self._repository)
        self._quality = EtlQualityService(engine, self._repository)
        self._execution = EtlExecutionService(
            engine,
            self._repository,
            self._quality,
        )

    def validate(self, request: EtlRunRequest) -> EtlValidateResponse:
        try:
            first, last = normalize_request(request, self._settings)
        except ValueError as exc:
            raise EtlPreconditionFailed() from exc
        try:
            checks, missing = self._preconditions.validate(first, last)
        except SQLAlchemyError as exc:
            raise EtlPreconditionFailed() from exc
        return EtlValidateResponse(
            valid=not missing,
            checks=checks,
            missing_conditions=missing,
        )

    def execute(
        self,
        actor_id: str,
        request: EtlRunRequest,
    ) -> EtlRunDetail:
        try:
            first, last = normalize_request(request, self._settings)
        except ValueError as exc:
            raise EtlPreconditionFailed() from exc
        try:
            _, missing = self._preconditions.validate(first, last)
        except SQLAlchemyError as exc:
            raise EtlPreconditionFailed() from exc
        if missing:
            raise EtlPreconditionFailed()
        try:
            run_id = self._execution.execute(
                actor_id,
                request,
                first,
                last,
            )
        except SQLAlchemyError as exc:
            raise EtlExecutionFailed() from exc
        run = self._repository.get_run(run_id)
        if run is None:
            raise EtlExecutionFailed()
        return EtlRunDetail.model_validate(run)

    def overview(self) -> EtlOverview:
        from app.modules.etl.overview import EtlOverviewService

        overview_service = EtlOverviewService(
            self._engine,
            self._repository,
            self._settings,
        )
        try:
            history_exists = self._repository.history_tables_exist()
        except SQLAlchemyError:
            logger.warning("etl_history_check_failed")
            history_exists = False
        if history_exists:
            try:
                self._repository.reconcile_interrupted(
                    self._settings.etl_run_timeout_minutes
                )
            except SQLAlchemyError:
                logger.warning("etl_reconciliation_failed")
        return overview_service.get()

    def procedures(self) -> EtlProcedureList:
        from app.modules.etl.overview import EtlOverviewService

        try:
            return EtlOverviewService(
                self._engine,
                self._repository,
                self._settings,
            ).procedures()
        except SQLAlchemyError as exc:
            raise EtlObjectsMissing() from exc

    def runs(
        self,
        page: int,
        page_size: int,
        status: RunStatus | None,
    ) -> EtlRunList:
        try:
            history_exists = self._repository.history_tables_exist()
        except SQLAlchemyError as exc:
            raise EtlHistoryMissing() from exc
        if not history_exists:
            raise EtlHistoryMissing()
        try:
            self._repository.reconcile_interrupted(
                self._settings.etl_run_timeout_minutes
            )
        except SQLAlchemyError:
            logger.warning("etl_reconciliation_failed")
        try:
            items, total = self._repository.list_runs(
                page,
                page_size,
                status,
            )
        except SQLAlchemyError as exc:
            raise EtlHistoryMissing() from exc
        return EtlRunList(
            items=[EtlRunSummary.model_validate(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def run(self, run_id: UUID) -> EtlRunDetail:
        try:
            history_exists = self._repository.history_tables_exist()
        except SQLAlchemyError as exc:
            raise EtlHistoryMissing() from exc
        if not history_exists:
            raise EtlHistoryMissing()
        try:
            run = self._repository.get_run(run_id)
        except SQLAlchemyError as exc:
            raise EtlHistoryMissing() from exc
        if run is None:
            raise EtlExecutionFailed()
        return EtlRunDetail.model_validate(run)

    def validation(self, run_id: UUID) -> EtlRunValidationResponse:
        try:
            history_exists = self._repository.history_tables_exist()
        except SQLAlchemyError as exc:
            raise EtlHistoryMissing() from exc
        if not history_exists:
            raise EtlHistoryMissing()
        try:
            run = self._repository.get_run(run_id)
        except SQLAlchemyError as exc:
            raise EtlHistoryMissing() from exc
        if run is None:
            raise EtlExecutionFailed()
        try:
            items = self._repository.validations(run_id)
        except SQLAlchemyError as exc:
            raise EtlHistoryMissing() from exc
        return EtlRunValidationResponse(
            run_id=str(run_id),
            quality_status=run["quality_status"],
            items=items,
        )


def get_etl_service() -> EtlService:
    try:
        engine = get_etl_engine()
    except (
        DatabaseNotConfigured,
        CoreEtlDatabaseConfigurationError,
        ImportError,
        SQLAlchemyError,
    ) as exc:
        raise EtlDatabaseConfigurationError() from exc
    return EtlService(engine, get_settings())


EtlServiceDependency = Annotated[EtlService, Depends(get_etl_service)]
