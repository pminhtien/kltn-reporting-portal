from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


RunType = Literal["ALL_DATA", "MONTH_RANGE", "SINGLE_MONTH"]
RunStatus = Literal["PENDING", "RUNNING", "SUCCESS", "FAILED"]
QualityStatus = Literal["NOT_CHECKED", "PASSED", "WARNING", "FAILED"]
CheckStatus = Literal["PASSED", "WARNING", "FAILED"]
Severity = Literal["ERROR", "WARNING"]


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EtlRunRequest(ContractModel):
    run_type: RunType
    from_month: date | None = None
    to_month: date | None = None
    month: date | None = None


class EtlValidationCheck(ContractModel):
    code: str
    status: CheckStatus
    message: str
    target_object: str | None = None


class EtlValidateResponse(ContractModel):
    valid: bool
    checks: list[EtlValidationCheck]
    missing_conditions: list[str]


class EtlDatabaseState(ContractModel):
    connected: bool
    name: str | None
    read_only: bool | None


class EtlOverview(ContractModel):
    database: EtlDatabaseState
    oltp_table_count: int
    dimension_table_count: int
    fact_table_count: int
    procedure_count: int
    data_from_month: date | None
    data_to_month: date | None
    latest_period: date | None
    default_from_month: date
    default_to_month: date
    latest_run: "EtlRunSummary | None"
    missing_conditions: list[str]


class EtlProcedure(ContractModel):
    name: str
    arguments: str
    exists: bool


class EtlProcedureList(ContractModel):
    procedures: list[EtlProcedure]


class EtlRunSummary(ContractModel):
    run_id: str
    actor_id: str
    run_type: RunType
    status: RunStatus
    first_month_end: date
    last_month_end: date
    procedure_name: str
    current_step: str | None
    started_at: datetime | None
    finished_at: datetime | None
    duration_ms: int | None
    error_code: str | None
    error_message: str | None
    quality_status: QualityStatus


class EtlRunDetail(EtlRunSummary):
    created_at: datetime
    updated_at: datetime


class EtlRunList(ContractModel):
    items: list[EtlRunSummary]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)


class EtlRunValidationItem(ContractModel):
    run_id: str
    check_code: str
    period_end: date
    target_object: str
    severity: Severity
    status: CheckStatus
    expected_value: str | None
    actual_value: str | None
    message: str | None
    checked_at: datetime


class EtlRunValidationResponse(ContractModel):
    run_id: str
    quality_status: QualityStatus
    items: list[EtlRunValidationItem]
