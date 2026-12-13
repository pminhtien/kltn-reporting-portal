from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


CheckStatus = Literal["PASSED", "WARNING", "FAILED"]


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DataQualityOverview(ContractModel):
    total: int = Field(ge=0)
    passed: int = Field(ge=0)
    warning: int = Field(ge=0)
    failed: int = Field(ge=0)
    latest_run_id: str | None
    latest_quality_status: str | None
    latest_finished_at: datetime | None
    rules: list[str]
    tables: list[str]


class DataQualityItem(ContractModel):
    run_id: str
    check_code: str
    period_end: date
    target_object: str
    severity: Literal["ERROR", "WARNING"]
    status: CheckStatus
    expected_value: str | None
    actual_value: str | None
    deviation: str | None
    message: str | None
    checked_at: datetime


class DataQualityList(ContractModel):
    items: list[DataQualityItem]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_pages: int = Field(ge=0)
