from typing import Literal

from pydantic import BaseModel, Field


class LivenessResponse(BaseModel):
    status: Literal["alive"] = "alive"


class DatabaseHealth(BaseModel):
    # None nghĩa là chưa xác định (chưa cấu hình hoặc chưa thể kiểm tra).
    connected: bool | None = None
    name: str | None = None
    read_only: bool | None = None


class SchemaHealth(BaseModel):
    name: str
    exists: bool
    table_count: int = Field(ge=0)
    procedure_count: int = Field(ge=0)
    missing_objects: list[str] = Field(default_factory=list)


ErrorCode = Literal[
    "DB_NOT_CONFIGURED",
    "DB_DRIVER_UNAVAILABLE",
    "DB_CONNECTION_FAILED",
    "DB_CHECK_FAILED",
    "WRONG_DATABASE",
    "READ_ONLY_REQUIRED",
    "REQUIRED_OBJECTS_MISSING",
]


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    database: DatabaseHealth = Field(default_factory=DatabaseHealth)
    schemas: list[SchemaHealth] = Field(default_factory=list)
    error_code: ErrorCode | None = None
