import asyncio
from collections.abc import Callable
from concurrent.futures import CancelledError as FutureCancelledError
from datetime import date
from typing import Annotated, Literal, NoReturn, ParamSpec, Protocol, TypeVar

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import Field
from sqlalchemy.exc import SQLAlchemyError, TimeoutError as SQLAlchemyTimeoutError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.source_data.errors import (
    SourceDataCancelledError,
    SourceDataConnectionError,
    SourceDataNotFoundError,
    SourceDataQueryError,
    SourceDataTimeoutError,
)
from app.modules.source_data.schemas import (
    AffiliationType,
    Collateral,
    Contract,
    ContractStatus,
    Customer,
    CustomerType,
    DateRangeParams,
    Disbursement,
    DisbursementStatus,
    ErrorEnvelope,
    FilterOptionsResponse,
    LoanTransaction,
    MonitoringResult,
    MonitoringType,
    PaginatedResponse,
    PaginationParams,
    PostDisbursementMonitoring,
    QTDNDOperation,
    RepaymentSchedule,
    TransactionType,
    ValidationErrorEnvelope,
)
from app.modules.source_data.service import CustomerService


router = APIRouter(
    prefix="/api/v1/source-data",
    tags=["Source Data"],
    responses={
        422: {"model": ValidationErrorEnvelope},
        404: {"model": ErrorEnvelope},
        499: {"model": ErrorEnvelope},
        500: {"model": ErrorEnvelope},
        501: {"model": ErrorEnvelope},
        503: {"model": ErrorEnvelope},
        504: {"model": ErrorEnvelope},
    },
)


class SourceDataService(Protocol):
    """Contract dịch vụ nhận Session chỉ đọc do get_db() cung cấp."""

    def list_customers(
        self,
        db: Session,
        pagination: PaginationParams,
        customer_types: list[CustomerType] | None,
        customer_statuses: list[str] | None,
        affiliation_types: list[AffiliationType] | None,
        search: str | None,
    ) -> PaginatedResponse[Customer]: ...

    def get_customer(self, db: Session, customer_id: int) -> Customer: ...

    def list_contracts(
        self,
        db: Session,
        pagination: PaginationParams,
        branch_ids: list[int] | None,
        loan_product_ids: list[int] | None,
        contract_statuses: list[ContractStatus] | None,
        date_range: DateRangeParams,
    ) -> PaginatedResponse[Contract]: ...

    def get_contract(self, db: Session, contract_id: int) -> Contract: ...

    def list_disbursements(
        self,
        db: Session,
        pagination: PaginationParams,
        loan_contract_ids: list[int] | None,
        disbursement_statuses: list[DisbursementStatus] | None,
        date_range: DateRangeParams,
    ) -> PaginatedResponse[Disbursement]: ...

    def get_disbursement(
        self,
        db: Session,
        disbursement_id: int,
    ) -> Disbursement: ...

    def list_repayment_schedules(
        self,
        db: Session,
        pagination: PaginationParams,
        disbursement_ids: list[int] | None,
        date_range: DateRangeParams,
    ) -> PaginatedResponse[RepaymentSchedule]: ...

    def get_repayment_schedule(
        self,
        db: Session,
        schedule_id: int,
    ) -> RepaymentSchedule: ...

    def list_transactions(
        self,
        db: Session,
        pagination: PaginationParams,
        disbursement_ids: list[int] | None,
        transaction_types: list[TransactionType] | None,
        date_range: DateRangeParams,
    ) -> PaginatedResponse[LoanTransaction]: ...

    def get_transaction(
        self,
        db: Session,
        loan_transaction_id: int,
    ) -> LoanTransaction: ...

    def list_collaterals(
        self,
        db: Session,
        pagination: PaginationParams,
        collateral_types: list[str] | None,
        collateral_statuses: list[str] | None,
        owner_customer_ids: list[int] | None,
    ) -> PaginatedResponse[Collateral]: ...

    def get_collateral(
        self,
        db: Session,
        collateral_id: int,
    ) -> Collateral: ...

    def list_post_disbursement_monitoring(
        self,
        db: Session,
        pagination: PaginationParams,
        loan_contract_ids: list[int] | None,
        monitoring_types: list[MonitoringType] | None,
        monitoring_results: list[MonitoringResult] | None,
        date_range: DateRangeParams,
    ) -> PaginatedResponse[PostDisbursementMonitoring]: ...

    def get_post_disbursement_monitoring(
        self,
        db: Session,
        monitoring_id: int,
    ) -> PostDisbursementMonitoring: ...

    def list_qtdnd_operations(
        self,
        db: Session,
        pagination: PaginationParams,
        qtdnd_customer_ids: list[int] | None,
        operating_statuses: list[str] | None,
        intervention_statuses: list[str] | None,
        reporting_compliance_statuses: list[str] | None,
        date_range: DateRangeParams,
    ) -> PaginatedResponse[QTDNDOperation]: ...

    def get_qtdnd_operation(
        self,
        db: Session,
        snapshot_id: int,
    ) -> QTDNDOperation: ...

    def filter_options(self, db: Session) -> FilterOptionsResponse: ...


def get_source_data_service() -> SourceDataService:
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail={
            "code": "SOURCE_DATA_SERVICE_NOT_IMPLEMENTED",
            "message": "Dịch vụ dữ liệu nguồn chưa được triển khai.",
        },
    )


def get_customer_service() -> CustomerService:
    return CustomerService()


P = ParamSpec("P")
T = TypeVar("T")


def _sqlstate(exc: SQLAlchemyError) -> str | None:
    candidates = (exc, getattr(exc, "orig", None), exc.__cause__)
    for candidate in candidates:
        if candidate is None:
            continue
        sqlstate = getattr(candidate, "sqlstate", None)
        if sqlstate is None:
            sqlstate = getattr(candidate, "pgcode", None)
        if sqlstate is None:
            diag = getattr(candidate, "diag", None)
            sqlstate = getattr(diag, "sqlstate", None)
        if isinstance(sqlstate, str):
            return sqlstate
    return None


def _diagnostic_text(exc: SQLAlchemyError) -> str:
    candidates = (getattr(exc, "orig", None), exc.__cause__)
    text_parts: list[str] = []
    for candidate in candidates:
        if candidate is None:
            continue
        diag = getattr(candidate, "diag", None)
        if diag is None:
            continue
        for attribute in ("message_primary", "message_detail", "context"):
            value = getattr(diag, attribute, None)
            if isinstance(value, str):
                text_parts.append(value)
    return " ".join(text_parts).lower()


def _raise_sqlalchemy_error(exc: SQLAlchemyError) -> NoReturn:
    sqlstate = _sqlstate(exc)
    diagnostic = _diagnostic_text(exc)
    connection_invalidated = bool(getattr(exc, "connection_invalidated", False))

    if connection_invalidated or (
        sqlstate is not None and sqlstate.startswith("08")
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DB_CONNECTION_LOST",
                "message": "Mất kết nối cơ sở dữ liệu.",
            },
        ) from exc

    if sqlstate == "57014" and "statement timeout" in diagnostic:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail={
                "code": "STATEMENT_TIMEOUT",
                "message": "Câu truy vấn vượt thời gian cho phép.",
            },
        ) from exc

    if sqlstate == "57014" and (
        "user request" in diagnostic
        or "query cancel" in diagnostic
        or "query cancelled" in diagnostic
    ):
        raise HTTPException(
            status_code=499,
            detail={
                "code": "REQUEST_CANCELLED",
                "message": "Yêu cầu truy vấn đã bị hủy.",
            },
        ) from exc

    if sqlstate == "55P03" and "lock timeout" in diagnostic:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail={
                "code": "LOCK_TIMEOUT",
                "message": "Truy vấn chờ khóa vượt thời gian cho phép.",
            },
        ) from exc

    if isinstance(exc, SQLAlchemyTimeoutError):
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail={
                "code": "QUERY_TIMEOUT",
                "message": "Truy vấn dữ liệu nguồn hết thời gian.",
            },
        ) from exc

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail={
            "code": "QUERY_ERROR",
            "message": "Không thể truy vấn dữ liệu nguồn.",
        },
    ) from exc


def _call(method: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    try:
        return method(*args, **kwargs)
    except HTTPException:
        raise
    except SourceDataNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": "Không tìm thấy dữ liệu nguồn."},
        ) from exc
    except SourceDataTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail={"code": "QUERY_TIMEOUT", "message": "Truy vấn dữ liệu nguồn hết thời gian."},
        ) from exc
    except SourceDataCancelledError as exc:
        raise HTTPException(
            status_code=499,
            detail={"code": "REQUEST_CANCELLED", "message": "Yêu cầu truy vấn đã bị hủy."},
        ) from exc
    except SourceDataConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "DB_CONNECTION_LOST", "message": "Mất kết nối cơ sở dữ liệu."},
        ) from exc
    except SourceDataQueryError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "QUERY_ERROR", "message": "Không thể truy vấn dữ liệu nguồn."},
        ) from exc
    except TimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail={"code": "QUERY_TIMEOUT", "message": "Truy vấn dữ liệu nguồn hết thời gian."},
        ) from exc
    except asyncio.CancelledError as exc:
        raise HTTPException(
            status_code=499,
            detail={"code": "REQUEST_CANCELLED", "message": "Yêu cầu truy vấn đã bị hủy."},
        ) from exc
    except FutureCancelledError as exc:
        raise HTTPException(
            status_code=499,
            detail={"code": "REQUEST_CANCELLED", "message": "Yêu cầu truy vấn đã bị hủy."},
        ) from exc
    except SQLAlchemyError as exc:
        _raise_sqlalchemy_error(exc)


def pagination_params(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> PaginationParams:
    return PaginationParams(page=page, page_size=page_size)


def date_range_params(
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
) -> DateRangeParams:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "VALIDATION_ERROR",
                "message": "Dữ liệu đầu vào không hợp lệ.",
                "errors": [
                    {
                        "loc": ["query", "date_from"],
                        "msg": "date_from phải nhỏ hơn hoặc bằng date_to.",
                        "type": "date_range",
                    }
                ],
            },
        )
    return DateRangeParams(date_from=date_from, date_to=date_to)


PositiveInt = Annotated[int, Field(gt=0)]


@router.get("/customers", response_model=PaginatedResponse[Customer])
def list_customers(
    service: Annotated[CustomerService, Depends(get_customer_service)],
    _db: Annotated[Session, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(pagination_params)],
    customer_type: Annotated[list[Literal["INDIVIDUAL", "CORPORATE", "QTDND"]] | None, Query()] = None,
    customer_status: Annotated[list[str] | None, Query()] = None,
    affiliation_type: Annotated[list[Literal["MEMBER", "STAFF"]] | None, Query()] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
) -> PaginatedResponse[Customer]:
    _ = _db
    return _call(
        service.list_customers,
        _db,
        pagination,
        customer_type,
        customer_status,
        affiliation_type,
        search,
    )


@router.get("/customers/{customer_id}", response_model=Customer)
def get_customer(
    customer_id: Annotated[int, Path(gt=0)],
    service: Annotated[CustomerService, Depends(get_customer_service)],
    _db: Annotated[Session, Depends(get_db)],
) -> Customer:
    _ = _db
    return _call(service.get_customer, _db, customer_id)


@router.get("/contracts", response_model=PaginatedResponse[Contract])
def list_contracts(
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(pagination_params)],
    date_range: Annotated[DateRangeParams, Depends(date_range_params)],
    branch_id: Annotated[list[PositiveInt] | None, Query()] = None,
    loan_product_id: Annotated[list[PositiveInt] | None, Query()] = None,
    contract_status: Annotated[list[ContractStatus] | None, Query()] = None,
) -> PaginatedResponse[Contract]:
    _ = _db
    return _call(
        service.list_contracts,
        _db,
        pagination,
        branch_id,
        loan_product_id,
        contract_status,
        date_range,
    )


@router.get("/contracts/{contract_id}", response_model=Contract)
def get_contract(
    contract_id: Annotated[int, Path(gt=0)],
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
) -> Contract:
    _ = _db
    return _call(service.get_contract, _db, contract_id)


@router.get("/disbursements", response_model=PaginatedResponse[Disbursement])
def list_disbursements(
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(pagination_params)],
    date_range: Annotated[DateRangeParams, Depends(date_range_params)],
    loan_contract_id: Annotated[list[PositiveInt] | None, Query()] = None,
    disbursement_status: Annotated[list[DisbursementStatus] | None, Query()] = None,
) -> PaginatedResponse[Disbursement]:
    _ = _db
    return _call(
        service.list_disbursements,
        _db,
        pagination,
        loan_contract_id,
        disbursement_status,
        date_range,
    )


@router.get("/disbursements/{disbursement_id}", response_model=Disbursement)
def get_disbursement(
    disbursement_id: Annotated[int, Path(gt=0)],
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
) -> Disbursement:
    _ = _db
    return _call(service.get_disbursement, _db, disbursement_id)


@router.get("/repayment-schedules", response_model=PaginatedResponse[RepaymentSchedule])
def list_repayment_schedules(
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(pagination_params)],
    date_range: Annotated[DateRangeParams, Depends(date_range_params)],
    disbursement_id: Annotated[list[PositiveInt] | None, Query()] = None,
) -> PaginatedResponse[RepaymentSchedule]:
    _ = _db
    return _call(
        service.list_repayment_schedules,
        _db,
        pagination,
        disbursement_id,
        date_range,
    )


@router.get("/repayment-schedules/{schedule_id}", response_model=RepaymentSchedule)
def get_repayment_schedule(
    schedule_id: Annotated[int, Path(gt=0)],
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
) -> RepaymentSchedule:
    _ = _db
    return _call(service.get_repayment_schedule, _db, schedule_id)


@router.get("/transactions", response_model=PaginatedResponse[LoanTransaction])
def list_transactions(
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(pagination_params)],
    date_range: Annotated[DateRangeParams, Depends(date_range_params)],
    disbursement_id: Annotated[list[PositiveInt] | None, Query()] = None,
    transaction_type: Annotated[list[TransactionType] | None, Query()] = None,
) -> PaginatedResponse[LoanTransaction]:
    _ = _db
    return _call(
        service.list_transactions,
        _db,
        pagination,
        disbursement_id,
        transaction_type,
        date_range,
    )


@router.get("/transactions/{loan_transaction_id}", response_model=LoanTransaction)
def get_transaction(
    loan_transaction_id: Annotated[int, Path(gt=0)],
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
) -> LoanTransaction:
    _ = _db
    return _call(service.get_transaction, _db, loan_transaction_id)


@router.get("/collaterals", response_model=PaginatedResponse[Collateral])
def list_collaterals(
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(pagination_params)],
    collateral_type: Annotated[list[str] | None, Query()] = None,
    collateral_status: Annotated[list[str] | None, Query()] = None,
    owner_customer_id: Annotated[list[PositiveInt] | None, Query()] = None,
) -> PaginatedResponse[Collateral]:
    _ = _db
    return _call(
        service.list_collaterals,
        _db,
        pagination,
        collateral_type,
        collateral_status,
        owner_customer_id,
    )


@router.get("/collaterals/{collateral_id}", response_model=Collateral)
def get_collateral(
    collateral_id: Annotated[int, Path(gt=0)],
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
) -> Collateral:
    _ = _db
    return _call(service.get_collateral, _db, collateral_id)


@router.get(
    "/post-disbursement-monitoring",
    response_model=PaginatedResponse[PostDisbursementMonitoring],
)
def list_post_disbursement_monitoring(
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(pagination_params)],
    date_range: Annotated[DateRangeParams, Depends(date_range_params)],
    loan_contract_id: Annotated[list[PositiveInt] | None, Query()] = None,
    monitoring_type: Annotated[list[MonitoringType] | None, Query()] = None,
    monitoring_result: Annotated[list[MonitoringResult] | None, Query()] = None,
) -> PaginatedResponse[PostDisbursementMonitoring]:
    _ = _db
    return _call(
        service.list_post_disbursement_monitoring,
        _db,
        pagination,
        loan_contract_id,
        monitoring_type,
        monitoring_result,
        date_range,
    )


@router.get(
    "/post-disbursement-monitoring/{monitoring_id}",
    response_model=PostDisbursementMonitoring,
)
def get_post_disbursement_monitoring(
    monitoring_id: Annotated[int, Path(gt=0)],
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
) -> PostDisbursementMonitoring:
    _ = _db
    return _call(service.get_post_disbursement_monitoring, _db, monitoring_id)


@router.get("/qtdnd-operations", response_model=PaginatedResponse[QTDNDOperation])
def list_qtdnd_operations(
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(pagination_params)],
    date_range: Annotated[DateRangeParams, Depends(date_range_params)],
    qtdnd_customer_id: Annotated[list[PositiveInt] | None, Query()] = None,
    operating_status: Annotated[list[str] | None, Query()] = None,
    intervention_status: Annotated[list[str] | None, Query()] = None,
    reporting_compliance_status: Annotated[list[str] | None, Query()] = None,
) -> PaginatedResponse[QTDNDOperation]:
    _ = _db
    return _call(
        service.list_qtdnd_operations,
        _db,
        pagination,
        qtdnd_customer_id,
        operating_status,
        intervention_status,
        reporting_compliance_status,
        date_range,
    )


@router.get("/qtdnd-operations/{snapshot_id}", response_model=QTDNDOperation)
def get_qtdnd_operation(
    snapshot_id: Annotated[int, Path(gt=0)],
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
) -> QTDNDOperation:
    _ = _db
    return _call(service.get_qtdnd_operation, _db, snapshot_id)


@router.get("/filter-options", response_model=FilterOptionsResponse)
def filter_options(
    service: Annotated[SourceDataService, Depends(get_source_data_service)],
    _db: Annotated[Session, Depends(get_db)],
) -> FilterOptionsResponse:
    _ = _db
    return _call(service.filter_options, _db)
