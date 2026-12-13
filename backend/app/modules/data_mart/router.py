from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.data_mart.schemas import (
    DataMartOverview,
    DataMartRows,
    DataMartTableName,
)
from app.modules.data_mart.service import DataMartService


router = APIRouter(prefix="/api/v1/data-mart", tags=["Data Mart"])


def get_data_mart_service() -> DataMartService:
    return DataMartService()


@router.get("/overview", response_model=DataMartOverview)
def overview(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[DataMartService, Depends(get_data_mart_service)],
) -> DataMartOverview:
    try:
        return service.overview(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DATA_MART_QUERY_ERROR",
                "message": "Không thể truy vấn tổng quan Data Mart.",
            },
        ) from exc


@router.get("/tables/{table_name}", response_model=DataMartRows)
def table_rows(
    table_name: DataMartTableName,
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[DataMartService, Depends(get_data_mart_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=100)] = None,
    period: Annotated[date | None, Query()] = None,
    filter_column: Annotated[str | None, Query(max_length=100)] = None,
    filter_value: Annotated[str | None, Query(max_length=100)] = None,
) -> DataMartRows:
    try:
        return service.rows(
            db,
            table_name,
            page,
            page_size,
            search.strip() if search else None,
            period,
            filter_column,
            filter_value,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "VALIDATION_ERROR", "message": str(exc)},
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DATA_MART_QUERY_ERROR",
                "message": "Không thể truy vấn dữ liệu Data Mart.",
            },
        ) from exc
