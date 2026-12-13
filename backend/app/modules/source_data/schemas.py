from datetime import date
from decimal import Decimal
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, model_validator


DecimalString = Annotated[
    Decimal,
    PlainSerializer(lambda value: str(value), return_type=str),
]

CustomerType = Literal["INDIVIDUAL", "CORPORATE", "QTDND"]
AffiliationType = Literal["MEMBER", "STAFF"]
ContractStatus = Literal["ACTIVE", "CANCELLED"]
DisbursementStatus = Literal["POSTED", "CANCELLED"]
TransactionType = Literal["REPAYMENT", "PREPAYMENT"]
AllocationType = Literal[
    "PRINCIPAL",
    "NORMAL_INTEREST",
    "OVERDUE_INTEREST",
    "FEE",
]
InterestRateType = Literal["NORMAL", "OVERDUE"]
MonitoringType = Literal[
    "REMOTE_MONITORING",
    "USE_OF_FUNDS_CHECK",
    "COLLATERAL_CHECK",
    "REPAYMENT_CHECK",
]
MonitoringResult = Literal["NORMAL", "VIOLATION_FOUND"]
SourceDataErrorCode = Literal[
    "SOURCE_DATA_SERVICE_NOT_IMPLEMENTED",
    "NOT_FOUND",
    "QUERY_ERROR",
    "QUERY_TIMEOUT",
    "STATEMENT_TIMEOUT",
    "LOCK_TIMEOUT",
    "REQUEST_CANCELLED",
    "DB_CONNECTION_LOST",
    "DB_UNAVAILABLE",
    "DB_NOT_CONFIGURED",
    "DB_DRIVER_UNAVAILABLE",
    "WRONG_DATABASE",
    "HTTP_ERROR",
]


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PaginationParams(ContractModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class DateRangeParams(ContractModel):
    date_from: date | None = None
    date_to: date | None = None


T = TypeVar("T")


class PaginatedResponse(ContractModel, Generic[T]):
    items: list[T]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_pages: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_total_pages(self) -> "PaginatedResponse[T]":
        expected = (
            (self.total + self.page_size - 1) // self.page_size
            if self.total > 0
            else 0
        )
        if self.total_pages != expected:
            raise ValueError("total_pages không khớp với total và page_size")
        return self


class FilterOption(ContractModel):
    value: str
    label: str


class ErrorDetail(ContractModel):
    code: SourceDataErrorCode
    message: str


class ErrorEnvelope(ContractModel):
    detail: ErrorDetail


class ValidationErrorItem(ContractModel):
    loc: list[str]
    msg: str
    type: str


class ValidationErrorDetail(ContractModel):
    code: Literal["VALIDATION_ERROR"]
    message: str
    errors: list[ValidationErrorItem]


class ValidationErrorEnvelope(ContractModel):
    detail: ValidationErrorDetail


class Customer(ContractModel):
    customer_id: int
    customer_code: str
    customer_type: CustomerType
    customer_name: str
    tax_code: str | None
    address: str | None
    phone_number: str | None
    email: str | None
    customer_status: str
    created_date: date
    affiliated_qtdnd_id: int | None
    affiliation_type: AffiliationType | None
    total_approved_amount: DecimalString | None
    coopbank_outstanding_principal: DecimalString | None
    as_of_date: date | None


class Contract(ContractModel):
    loan_contract_id: int
    contract_no: str
    customer_id: int
    branch_id: int
    loan_product_id: int
    credit_officer_id: int | None
    contract_date: date
    effective_date: date | None
    approved_amount: DecimalString
    disbursement_method: str | None
    repayment_method: str | None
    contract_status: ContractStatus
    total_disbursement_amount: DecimalString | None
    principal_paid: DecimalString | None
    normal_interest_paid: DecimalString | None
    overdue_interest_paid: DecimalString | None
    fee_paid: DecimalString | None
    remaining_principal: DecimalString | None
    as_of_date: date | None


class InterestRateHistory(ContractModel):
    interest_rate_history_id: int
    disbursement_id: int
    rate_type: InterestRateType
    applied_rate: DecimalString
    effective_from: date
    effective_to: date | None


class Disbursement(ContractModel):
    disbursement_id: int
    debt_note_no: str
    loan_contract_id: int
    disbursement_date: date
    disbursement_amount: DecimalString
    maturity_date: date
    disbursement_status: DisbursementStatus
    interest_rates: list[InterestRateHistory]
    principal_paid: DecimalString | None
    normal_interest_paid: DecimalString | None
    overdue_interest_paid: DecimalString | None
    fee_paid: DecimalString | None
    remaining_principal: DecimalString | None
    normal_interest_rate: DecimalString | None
    overdue_interest_rate: DecimalString | None
    as_of_date: date | None


class RepaymentScheduleDetail(ContractModel):
    schedule_detail_id: int
    schedule_id: int
    installment_no: int
    due_date: date
    principal_due: DecimalString
    interest_due: DecimalString
    normal_interest_due: DecimalString | None
    overdue_interest_due: DecimalString | None
    fee_due: DecimalString


class RepaymentSchedule(ContractModel):
    schedule_id: int
    disbursement_id: int
    restructure_id: int | None
    schedule_version: int
    effective_from: date
    details: list[RepaymentScheduleDetail]
    total_principal_due: DecimalString | None
    total_normal_interest_due: DecimalString | None
    total_overdue_interest_due: DecimalString | None
    total_fee_due: DecimalString | None
    as_of_date: date | None


class LoanTransactionAllocation(ContractModel):
    allocation_id: int
    loan_transaction_id: int
    schedule_detail_id: int
    allocation_type: AllocationType
    allocated_amount: DecimalString


class LoanTransaction(ContractModel):
    loan_transaction_id: int
    disbursement_id: int
    transaction_date: date
    transaction_type: TransactionType
    allocations: list[LoanTransactionAllocation]


class CollateralValuation(ContractModel):
    valuation_id: int
    collateral_id: int
    valuation_date: date
    valuation_amount: DecimalString
    valuation_method: str | None


class LoanCollateral(ContractModel):
    loan_collateral_id: int
    loan_contract_id: int
    collateral_id: int
    secured_amount: DecimalString
    effective_date: date
    release_date: date | None


class Collateral(ContractModel):
    collateral_id: int
    collateral_code: str
    collateral_type: str
    collateral_description: str | None
    owner_customer_id: int | None
    owner_name: str | None
    collateral_status: str | None
    valuations: list[CollateralValuation]
    loan_links: list[LoanCollateral]


class UseOfFundsCheck(ContractModel):
    use_of_funds_check_id: int
    monitoring_id: int
    disbursement_id: int
    verified_amount: DecimalString
    misused_amount: DecimalString


class PostDisbursementMonitoring(ContractModel):
    monitoring_id: int
    loan_contract_id: int
    monitoring_date: date
    monitoring_type: MonitoringType
    monitoring_result: MonitoringResult
    performed_by: int | None
    use_of_funds_checks: list[UseOfFundsCheck]


class QTDNDOperation(ContractModel):
    snapshot_id: int
    qtdnd_customer_id: int
    as_of_date: date
    capital_adequacy_ratio: DecimalString | None
    annual_contribution_amount: DecimalString | None
    internal_credit_rating: str | None
    operating_status: str | None
    intervention_status: str | None
    reporting_compliance_status: str | None
    own_total_loans: DecimalString | None
    own_overdue_debt_amount: DecimalString | None
    own_bad_debt_amount: DecimalString | None
    coopbank_outstanding_principal: DecimalString | None


class FilterOptionsResponse(ContractModel):
    branches: list[FilterOption]
    loan_products: list[FilterOption]
    customer_types: list[FilterOption]
    customer_statuses: list[FilterOption]
    affiliation_types: list[FilterOption]
    contract_statuses: list[FilterOption]
    disbursement_statuses: list[FilterOption]
    transaction_types: list[FilterOption]
    monitoring_types: list[FilterOption]
    monitoring_results: list[FilterOption]
    collateral_types: list[FilterOption]
    collateral_statuses: list[FilterOption]
    qtdnd_operating_statuses: list[FilterOption]
    qtdnd_intervention_statuses: list[FilterOption]
    qtdnd_reporting_compliance_statuses: list[FilterOption]
