from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.data_quality.schemas import (
    CheckStatus,
    DataQualityList,
    DataQualityOverview,
)
from app.modules.data_quality.service import DataQualityService


router = APIRouter(prefix="/api/v1/data-quality", tags=["Data Quality"])


def get_data_quality_service() -> DataQualityService:
    return DataQualityService()


@router.get("/overview", response_model=DataQualityOverview)
def overview(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[DataQualityService, Depends(get_data_quality_service)],
) -> DataQualityOverview:
    try:
        return service.overview(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DATA_QUALITY_QUERY_ERROR",
                "message": "Không thể truy vấn tổng quan kiểm thử dữ liệu.",
            },
        ) from exc


@router.get("/results", response_model=DataQualityList)
def results(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[DataQualityService, Depends(get_data_quality_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    period_end: Annotated[date | None, Query()] = None,
    table_name: Annotated[str | None, Query(max_length=100)] = None,
    rule: Annotated[str | None, Query(max_length=100)] = None,
    status_filter: Annotated[CheckStatus | None, Query(alias="status")] = None,
) -> DataQualityList:
    try:
        return service.list_results(
            db,
            page,
            page_size,
            period_end,
            table_name,
            rule,
            status_filter,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DATA_QUALITY_QUERY_ERROR",
                "message": "Không thể truy vấn kết quả kiểm thử dữ liệu.",
            },
        ) from exc
