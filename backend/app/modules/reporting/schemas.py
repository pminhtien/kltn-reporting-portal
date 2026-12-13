from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer


DecimalString = Annotated[
    Decimal,
    PlainSerializer(lambda value: str(value), return_type=str),
]


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FilterOption(ContractModel):
    value: str
    label: str


class BC01AvailablePeriod(ContractModel):
    from_month: date
    to_month: date


class BC01FilterOptions(ContractModel):
    branches: list[FilterOption]
    loan_products: list[FilterOption]
    customer_types: list[FilterOption]
    period: BC01AvailablePeriod


class BC01Item(ContractModel):
    branch_id: int
    branch_name: str
    customer_id: int
    customer_code: str
    customer_name: str
    customer_type: str
    loan_contract_id: int
    contract_no: str
    disbursement_id: int
    debt_note_no: str
    loan_product_id: int
    product_name: str
    opening_balance: DecimalString
    disbursement_amount: DecimalString
    principal_collected: DecimalString
    ending_balance: DecimalString
    balance_change: DecimalString


class BC01Totals(ContractModel):
    opening_balance: DecimalString
    disbursement_amount: DecimalString
    principal_collected: DecimalString
    ending_balance: DecimalString
    balance_change: DecimalString


class BC01Period(ContractModel):
    from_month: date
    to_month: date


class BC01Response(ContractModel):
    items: list[BC01Item]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_pages: int = Field(ge=0)
    totals: BC01Totals
    period: BC01Period


class BC02Item(ContractModel):
    branch_id: int
    branch_name: str
    customer_id: int
    customer_code: str
    customer_name: str
    customer_type: str
    loan_contract_id: int
    contract_no: str
    disbursement_id: int
    debt_note_no: str
    loan_product_id: int
    product_name: str
    ending_balance: DecimalString
    debt_group_code: int
    previous_debt_group_code: int | None
    bad_debt_amount: DecimalString
    overdue_principal_amount: DecimalString
    dpd: int


class BC02Totals(ContractModel):
    ending_balance: DecimalString
    bad_debt_amount: DecimalString
    overdue_principal_amount: DecimalString
    bad_debt_ratio: DecimalString | None
    overdue_ratio: DecimalString | None


class BC02Period(ContractModel):
    report_month: date


class BC02Response(ContractModel):
    items: list[BC02Item]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_pages: int = Field(ge=0)
    totals: BC02Totals
    period: BC02Period


class BC02FilterOptions(ContractModel):
    branches: list[FilterOption]
    loan_products: list[FilterOption]
    customer_types: list[FilterOption]
    debt_groups: list[FilterOption]
    period: BC01AvailablePeriod


class BC03Item(ContractModel):
    branch_id: int
    branch_name: str
    customer_id: int
    customer_code: str
    customer_name: str
    loan_contract_id: int
    contract_no: str
    disbursement_id: int
    debt_note_no: str
    loan_product_id: int
    product_name: str
    cum_principal_due: DecimalString
    cum_principal_paid: DecimalString
    unpaid_principal_due: DecimalString
    cum_interest_due: DecimalString
    cum_interest_paid: DecimalString
    unpaid_interest_due: DecimalString
    current_maturity_date: date
    days_to_maturity: int
    restructure_count: int


class BC03Totals(ContractModel):
    cum_principal_due: DecimalString
    cum_principal_paid: DecimalString
    unpaid_principal_due: DecimalString
    cum_interest_due: DecimalString
    cum_interest_paid: DecimalString
    unpaid_interest_due: DecimalString


class BC03Period(ContractModel):
    report_month: date


class BC03Response(ContractModel):
    items: list[BC03Item]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_pages: int = Field(ge=0)
    totals: BC03Totals
    period: BC03Period


class BC03FilterOptions(ContractModel):
    branches: list[FilterOption]
    loan_products: list[FilterOption]
    period: BC01AvailablePeriod


class BC04Item(ContractModel):
    branch_id: int
    branch_name: str
    customer_id: int
    customer_code: str
    customer_name: str
    customer_type: str
    loan_contract_id: int
    contract_no: str
    loan_product_id: int
    product_name: str
    ending_principal_balance: DecimalString
    allocated_collateral_value: DecimalString
    coverage_ratio: DecimalString | None
    monthly_monitoring_count: int
    last_monitoring_date: date | None
    days_since_last_monitoring: int
    misuse_case_count: int
    misuse_amount: DecimalString


class BC04Totals(ContractModel):
    ending_principal_balance: DecimalString
    allocated_collateral_value: DecimalString
    coverage_ratio: DecimalString | None
    monthly_monitoring_count: int
    misuse_amount: DecimalString


class BC04Period(ContractModel):
    report_month: date


class BC04Response(ContractModel):
    items: list[BC04Item]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_pages: int = Field(ge=0)
    totals: BC04Totals
    period: BC04Period


class BC04FilterOptions(ContractModel):
    branches: list[FilterOption]
    loan_products: list[FilterOption]
    customer_types: list[FilterOption]
    period: BC01AvailablePeriod


class BC05Item(ContractModel):
    branch_id: int | None
    branch_name: str | None
    branch_count: int
    customer_id: int
    customer_code: str
    customer_name: str
    qtdnd_code: str | None
    coopbank_outstanding: DecimalString
    own_total_outstanding: DecimalString | None
    own_overdue_amount: DecimalString | None
    own_bad_debt_amount: DecimalString | None
    own_npl_ratio: DecimalString | None
    capital_adequacy_ratio: DecimalString | None
    internal_credit_rating: str | None
    operating_status: str | None
    intervention_status: str | None
    reporting_compliance_status: str | None
    actual_observation_date: date


class BC05Totals(ContractModel):
    coopbank_outstanding: DecimalString
    own_total_outstanding: DecimalString | None
    own_overdue_amount: DecimalString | None
    own_bad_debt_amount: DecimalString | None
    own_npl_ratio: DecimalString | None


class BC05Period(ContractModel):
    report_month: date


class BC05Response(ContractModel):
    items: list[BC05Item]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_pages: int = Field(ge=0)
    totals: BC05Totals
    period: BC05Period


class BC05FilterOptions(ContractModel):
    branches: list[FilterOption]
    qtdnds: list[FilterOption]
    operating_statuses: list[FilterOption]
    credit_ratings: list[FilterOption]
    compliance_statuses: list[FilterOption]
    period: BC01AvailablePeriod


BC01CustomerType = Literal["INDIVIDUAL", "CORPORATE", "QTDND"]
BC01SortBy = Literal[
    "customer_code",
    "customer_name",
    "contract_no",
    "debt_note_no",
    "branch_name",
    "product_name",
    "opening_balance",
    "disbursement_amount",
    "principal_collected",
    "ending_balance",
    "balance_change",
]
BC01SortDirection = Literal["asc", "desc"]

BC02SortBy = Literal[
    "customer_code", "customer_name", "contract_no", "debt_note_no",
    "branch_name", "product_name", "ending_balance", "debt_group_code",
    "bad_debt_amount", "overdue_principal_amount", "dpd",
]
BC02SortDirection = Literal["asc", "desc"]

BC03SortBy = Literal[
    "customer_code", "customer_name", "contract_no", "debt_note_no",
    "branch_name", "product_name", "cum_principal_due",
    "cum_principal_paid", "unpaid_principal_due", "cum_interest_due",
    "cum_interest_paid", "unpaid_interest_due", "current_maturity_date",
    "days_to_maturity", "restructure_count",
]
BC03SortDirection = Literal["asc", "desc"]

BC04SortBy = Literal[
    "customer_code", "customer_name", "contract_no", "branch_name",
    "product_name", "ending_principal_balance", "allocated_collateral_value",
    "coverage_ratio", "monthly_monitoring_count", "last_monitoring_date",
    "days_since_last_monitoring", "misuse_case_count", "misuse_amount",
]
BC04SortDirection = Literal["asc", "desc"]

BC05SortBy = Literal[
    "customer_code", "customer_name", "qtdnd_code", "branch_name",
    "coopbank_outstanding", "own_total_outstanding", "own_overdue_amount",
    "own_bad_debt_amount", "own_npl_ratio", "capital_adequacy_ratio",
    "internal_credit_rating", "actual_observation_date",
]
BC05SortDirection = Literal["asc", "desc"]

BC03ObligationStatus = Literal["NO_UNPAID", "HAS_UNPAID", "OVERDUE"]
BC03RestructureStatus = Literal["RESTRUCTURED", "NOT_RESTRUCTURED"]
BC04MonitoringStatus = Literal["HAS_MONITORING", "NO_MONITORING"]
BC04MisuseStatus = Literal["VIOLATION_FOUND", "NORMAL"]
