from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError, TimeoutError as SQLAlchemyTimeoutError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.reporting.schemas import (
    BC01CustomerType,
    BC01FilterOptions,
    BC01Response,
    BC01SortBy,
    BC01SortDirection,
)
from app.modules.reporting.service import ReportingService


router = APIRouter(prefix="/api/v1/reporting", tags=["Reporting"])


def get_reporting_service() -> ReportingService:
    return ReportingService()


@router.get("/bc01/filter-options", response_model=BC01FilterOptions)
def get_bc01_filter_options(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ReportingService, Depends(get_reporting_service)],
) -> BC01FilterOptions:
    try:
        return service.filter_options(db)
    except SQLAlchemyTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail={
                "code": "QUERY_TIMEOUT",
                "message": "Truy vấn dữ liệu báo cáo quá thời gian.",
            },
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "QUERY_ERROR",
                "message": "Không thể truy vấn dữ liệu báo cáo.",
            },
        ) from exc


@router.get("/bc01", response_model=BC01Response)
def get_bc01(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ReportingService, Depends(get_reporting_service)],
    from_month: Annotated[date, Query()],
    to_month: Annotated[date, Query()],
    branch_id: Annotated[int | None, Query()] = None,
    loan_product_id: Annotated[int | None, Query()] = None,
    customer_type: Annotated[BC01CustomerType | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    sort_by: Annotated[BC01SortBy, Query()] = "customer_code",
    sort_direction: Annotated[BC01SortDirection, Query()] = "asc",
) -> BC01Response:
    if from_month > to_month:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "VALIDATION_ERROR",
                "message": "Tháng bắt đầu không được sau tháng kết thúc.",
            },
        )

    try:
        return service.list_bc01(
            db=db,
            from_month=from_month,
            to_month=to_month,
            branch_id=branch_id,
            loan_product_id=loan_product_id,
            customer_type=customer_type,
            search=search.strip() if search else None,
            page=page,
            page_size=page_size,
            sort_by=sort_by,
            sort_direction=sort_direction,
        )
    except SQLAlchemyTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail={
                "code": "QUERY_TIMEOUT",
                "message": "Truy vấn dữ liệu báo cáo quá thời gian.",
            },
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "QUERY_ERROR",
                "message": "Không thể truy vấn dữ liệu báo cáo.",
            },
        ) from exc
