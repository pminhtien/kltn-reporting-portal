from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


DataMartTableName = Literal[
    "dim_date",
    "dim_customer",
    "dim_branch",
    "dim_loan_contract",
    "dim_loan_disbursement",
    "dim_loan_product",
    "dim_debt_group",
    "fact_contract_monthly",
    "fact_disbursement_monthly",
    "fact_qtdnd_monthly",
]


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DataMartTable(ContractModel):
    name: DataMartTableName
    kind: Literal["DIMENSION", "FACT"]
    label: str
    description: str
    grain: str
    row_count: int = Field(ge=0)
    data_from: date | None
    data_to: date | None
    loaded_at: datetime | None
    columns: list[str]


class DataMartOverview(ContractModel):
    tables: list[DataMartTable]
    latest_loaded_at: datetime | None


class DataMartRows(ContractModel):
    table_name: DataMartTableName
    columns: list[str]
    items: list[dict[str, str | int | float | bool | None]]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_pages: int = Field(ge=0)
