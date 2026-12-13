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
