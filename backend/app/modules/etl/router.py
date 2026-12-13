from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.modules.etl.errors import EtlError
from app.modules.etl.schemas import (
    EtlOverview,
    EtlProcedureList,
    EtlRunDetail,
    EtlRunList,
    EtlRunRequest,
    EtlRunValidationResponse,
    EtlValidateResponse,
    RunStatus,
)
from app.modules.etl.service import EtlServiceDependency


router = APIRouter(prefix="/api/v1/etl", tags=["ETL"])


def _raise_etl_error(exc: EtlError) -> None:
    raise HTTPException(
        status_code=exc.http_status,
        detail={"code": exc.code, "message": exc.message},
    ) from exc


@router.get(
    "/overview",
    response_model=EtlOverview,
)
def overview(
    service: EtlServiceDependency,
) -> EtlOverview:
    try:
        return service.overview()
    except EtlError as exc:
        _raise_etl_error(exc)
        raise AssertionError("unreachable")


@router.get("/procedures", response_model=EtlProcedureList)
def procedures(
    service: EtlServiceDependency,
) -> EtlProcedureList:
    try:
        return service.procedures()
    except EtlError as exc:
        _raise_etl_error(exc)
        raise AssertionError("unreachable")


@router.post("/validate", response_model=EtlValidateResponse)
def validate(
    request: EtlRunRequest,
    service: EtlServiceDependency,
) -> EtlValidateResponse:
    try:
        return service.validate(request)
    except EtlError as exc:
        _raise_etl_error(exc)
        raise AssertionError("unreachable")


@router.post("/runs", response_model=EtlRunDetail)
def run_etl(
    request: EtlRunRequest,
    service: EtlServiceDependency,
) -> EtlRunDetail:
    try:
        return service.execute("USER_4", request)
    except EtlError as exc:
        _raise_etl_error(exc)
        raise AssertionError("unreachable")


@router.get("/runs", response_model=EtlRunList)
def list_runs(
    service: EtlServiceDependency,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: RunStatus | None = Query(None, alias="status"),
) -> EtlRunList:
    try:
        return service.runs(page, page_size, status_filter)
    except EtlError as exc:
        _raise_etl_error(exc)
        raise AssertionError("unreachable")


@router.get("/runs/{run_id}", response_model=EtlRunDetail)
def get_run(
    run_id: UUID,
    service: EtlServiceDependency,
) -> EtlRunDetail:
    try:
        return service.run(run_id)
    except EtlError as exc:
        _raise_etl_error(exc)
        raise AssertionError("unreachable")


@router.get(
    "/runs/{run_id}/validation",
    response_model=EtlRunValidationResponse,
)
def get_run_validation(
    run_id: UUID,
    service: EtlServiceDependency,
) -> EtlRunValidationResponse:
    try:
        return service.validation(run_id)
    except EtlError as exc:
        _raise_etl_error(exc)
        raise AssertionError("unreachable")
