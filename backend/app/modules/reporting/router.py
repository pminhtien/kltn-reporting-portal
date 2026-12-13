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
    BC02FilterOptions,
    BC02Response,
    BC02SortBy,
    BC02SortDirection,
    BC03FilterOptions,
    BC03ObligationStatus,
    BC03RestructureStatus,
    BC03Response,
    BC03SortBy,
    BC03SortDirection,
    BC04FilterOptions,
    BC04MisuseStatus,
    BC04MonitoringStatus,
    BC04Response,
    BC04SortBy,
    BC04SortDirection,
    BC05FilterOptions,
    BC05Response,
    BC05SortBy,
    BC05SortDirection,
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


@router.get("/bc02/filter-options", response_model=BC02FilterOptions)
def get_bc02_filter_options(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ReportingService, Depends(get_reporting_service)],
) -> BC02FilterOptions:
    try:
        return service.filter_options_bc02(db)
    except SQLAlchemyTimeoutError as exc:
        raise HTTPException(status_code=504, detail={
            "code": "QUERY_TIMEOUT",
            "message": "Truy vấn dữ liệu báo cáo quá thời gian.",
        }) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail={
            "code": "QUERY_ERROR",
            "message": "Không thể truy vấn dữ liệu báo cáo.",
        }) from exc


@router.get("/bc02", response_model=BC02Response)
def get_bc02(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ReportingService, Depends(get_reporting_service)],
    report_month: Annotated[date, Query()],
    branch_id: Annotated[int | None, Query()] = None,
    loan_product_id: Annotated[int | None, Query()] = None,
    customer_type: Annotated[BC01CustomerType | None, Query()] = None,
    debt_group: Annotated[int | None, Query(ge=1, le=5)] = None,
    dpd_min: Annotated[int | None, Query(ge=0)] = None,
    dpd_max: Annotated[int | None, Query(ge=0)] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    sort_by: Annotated[BC02SortBy, Query()] = "customer_code",
    sort_direction: Annotated[BC02SortDirection, Query()] = "asc",
) -> BC02Response:
    if dpd_min is not None and dpd_max is not None and dpd_min > dpd_max:
        raise HTTPException(status_code=422, detail={
            "code": "VALIDATION_ERROR",
            "message": "DPD bắt đầu không được lớn hơn DPD kết thúc.",
        })
    try:
        return service.list_bc02(
            db=db, report_month=report_month, branch_id=branch_id,
            loan_product_id=loan_product_id, customer_type=customer_type,
            debt_group=debt_group, dpd_min=dpd_min, dpd_max=dpd_max,
            search=search.strip() if search else None, page=page,
            page_size=page_size, sort_by=sort_by, sort_direction=sort_direction,
        )
    except SQLAlchemyTimeoutError as exc:
        raise HTTPException(status_code=504, detail={
            "code": "QUERY_TIMEOUT",
            "message": "Truy vấn dữ liệu báo cáo quá thời gian.",
        }) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail={
            "code": "QUERY_ERROR",
            "message": "Không thể truy vấn dữ liệu báo cáo.",
        }) from exc


@router.get("/bc03/filter-options", response_model=BC03FilterOptions)
def get_bc03_filter_options(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ReportingService, Depends(get_reporting_service)],
) -> BC03FilterOptions:
    try:
        return service.filter_options_bc03(db)
    except SQLAlchemyTimeoutError as exc:
        raise HTTPException(status_code=504, detail={
            "code": "QUERY_TIMEOUT",
            "message": "Truy vấn dữ liệu báo cáo quá thời gian.",
        }) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail={
            "code": "QUERY_ERROR",
            "message": "Không thể truy vấn dữ liệu báo cáo.",
        }) from exc


@router.get("/bc03", response_model=BC03Response)
def get_bc03(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ReportingService, Depends(get_reporting_service)],
    report_month: Annotated[date, Query()],
    branch_id: Annotated[int | None, Query()] = None,
    loan_product_id: Annotated[int | None, Query()] = None,
    obligation_status: Annotated[BC03ObligationStatus | None, Query()] = None,
    restructure_status: Annotated[BC03RestructureStatus | None, Query()] = None,
    maturity_from: Annotated[date | None, Query()] = None,
    maturity_to: Annotated[date | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    sort_by: Annotated[BC03SortBy, Query()] = "customer_code",
    sort_direction: Annotated[BC03SortDirection, Query()] = "asc",
) -> BC03Response:
    if maturity_from and maturity_to and maturity_from > maturity_to:
        raise HTTPException(status_code=422, detail={
            "code": "VALIDATION_ERROR",
            "message": "Ngày đáo hạn bắt đầu không được sau ngày kết thúc.",
        })
    try:
        return service.list_bc03(
            db=db, report_month=report_month, branch_id=branch_id,
            loan_product_id=loan_product_id, obligation_status=obligation_status,
            restructure_status=restructure_status, maturity_from=maturity_from,
            maturity_to=maturity_to, search=search.strip() if search else None,
            page=page, page_size=page_size, sort_by=sort_by,
            sort_direction=sort_direction,
        )
    except SQLAlchemyTimeoutError as exc:
        raise HTTPException(status_code=504, detail={
            "code": "QUERY_TIMEOUT",
            "message": "Truy vấn dữ liệu báo cáo quá thời gian.",
        }) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail={
            "code": "QUERY_ERROR",
            "message": "Không thể truy vấn dữ liệu báo cáo.",
        }) from exc


@router.get("/bc04/filter-options", response_model=BC04FilterOptions)
def get_bc04_filter_options(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ReportingService, Depends(get_reporting_service)],
) -> BC04FilterOptions:
    try:
        return service.filter_options_bc04(db)
    except SQLAlchemyTimeoutError as exc:
        raise HTTPException(status_code=504, detail={
            "code": "QUERY_TIMEOUT",
            "message": "Truy vấn dữ liệu báo cáo quá thời gian.",
        }) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail={
            "code": "QUERY_ERROR",
            "message": "Không thể truy vấn dữ liệu báo cáo.",
        }) from exc


@router.get("/bc04", response_model=BC04Response)
def get_bc04(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ReportingService, Depends(get_reporting_service)],
    report_month: Annotated[date, Query()],
    branch_id: Annotated[int | None, Query()] = None,
    loan_product_id: Annotated[int | None, Query()] = None,
    customer_type: Annotated[BC01CustomerType | None, Query()] = None,
    monitoring_status: Annotated[BC04MonitoringStatus | None, Query()] = None,
    misuse_status: Annotated[BC04MisuseStatus | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    sort_by: Annotated[BC04SortBy, Query()] = "customer_code",
    sort_direction: Annotated[BC04SortDirection, Query()] = "asc",
) -> BC04Response:
    try:
        return service.list_bc04(
            db=db, report_month=report_month, branch_id=branch_id,
            loan_product_id=loan_product_id, customer_type=customer_type,
            monitoring_status=monitoring_status, misuse_status=misuse_status,
            search=search.strip() if search else None, page=page,
            page_size=page_size, sort_by=sort_by, sort_direction=sort_direction,
        )
    except SQLAlchemyTimeoutError as exc:
        raise HTTPException(status_code=504, detail={
            "code": "QUERY_TIMEOUT",
            "message": "Truy vấn dữ liệu báo cáo quá thời gian.",
        }) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail={
            "code": "QUERY_ERROR",
            "message": "Không thể truy vấn dữ liệu báo cáo.",
        }) from exc


@router.get("/bc05/filter-options", response_model=BC05FilterOptions)
def get_bc05_filter_options(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ReportingService, Depends(get_reporting_service)],
) -> BC05FilterOptions:
    try:
        return service.filter_options_bc05(db)
    except SQLAlchemyTimeoutError as exc:
        raise HTTPException(status_code=504, detail={
            "code": "QUERY_TIMEOUT",
            "message": "Truy vấn dữ liệu báo cáo quá thời gian.",
        }) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail={
            "code": "QUERY_ERROR",
            "message": "Không thể truy vấn dữ liệu báo cáo.",
        }) from exc


@router.get("/bc05", response_model=BC05Response)
def get_bc05(
    db: Annotated[Session, Depends(get_db)],
    service: Annotated[ReportingService, Depends(get_reporting_service)],
    report_month: Annotated[date, Query()],
    branch_id: Annotated[int | None, Query()] = None,
    qtdnd_customer_id: Annotated[int | None, Query()] = None,
    operating_status: Annotated[str | None, Query(max_length=50)] = None,
    credit_rating: Annotated[str | None, Query(max_length=20)] = None,
    compliance_status: Annotated[str | None, Query(max_length=50)] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    sort_by: Annotated[BC05SortBy, Query()] = "customer_code",
    sort_direction: Annotated[BC05SortDirection, Query()] = "asc",
) -> BC05Response:
    try:
        return service.list_bc05(
            db=db, report_month=report_month, branch_id=branch_id,
            qtdnd_customer_id=qtdnd_customer_id, operating_status=operating_status,
            credit_rating=credit_rating, compliance_status=compliance_status,
            search=search.strip() if search else None, page=page,
            page_size=page_size, sort_by=sort_by, sort_direction=sort_direction,
        )
    except SQLAlchemyTimeoutError as exc:
        raise HTTPException(status_code=504, detail={
            "code": "QUERY_TIMEOUT",
            "message": "Truy vấn dữ liệu báo cáo quá thời gian.",
        }) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail={
            "code": "QUERY_ERROR",
            "message": "Không thể truy vấn dữ liệu báo cáo.",
        }) from exc
