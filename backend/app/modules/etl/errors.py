from fastapi import status


class EtlError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        http_status: int = status.HTTP_503_SERVICE_UNAVAILABLE,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class EtlDatabaseConfigurationError(EtlError):
    def __init__(self) -> None:
        super().__init__(
            "ETL_DB_CONFIGURATION_INVALID",
            "Cấu hình kết nối ETL không hợp lệ.",
        )


class EtlConnectionError(EtlError):
    def __init__(self) -> None:
        super().__init__(
            "ETL_CONNECTION_ERROR",
            "Không thể kết nối tới cơ sở dữ liệu ETL.",
        )


class EtlWrongDatabase(EtlError):
    def __init__(self) -> None:
        super().__init__(
            "WRONG_DATABASE",
            "Kết nối ETL không phải database kltn_sim.",
        )


class EtlHistoryMissing(EtlError):
    def __init__(self) -> None:
        super().__init__(
            "ETL_HISTORY_MISSING",
            "Chưa có bảng nhật ký ETL cần thiết.",
        )


class EtlObjectsMissing(EtlError):
    def __init__(self) -> None:
        super().__init__(
            "ETL_OBJECTS_MISSING",
            "Thiếu schema, bảng hoặc procedure ETL cần thiết.",
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        )


class EtlAlreadyRunning(EtlError):
    def __init__(self) -> None:
        super().__init__(
            "ETL_ALREADY_RUNNING",
            "Đang có phiên ETL khác chạy.",
            status.HTTP_409_CONFLICT,
        )


class EtlPreconditionFailed(EtlError):
    def __init__(self) -> None:
        super().__init__(
            "ETL_PRECONDITION_FAILED",
            "Điều kiện trước khi chạy ETL chưa đạt.",
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        )


class EtlExecutionFailed(EtlError):
    def __init__(self) -> None:
        super().__init__(
            "ETL_EXECUTION_FAILED",
            "ETL thất bại; dữ liệu đã được rollback.",
        )


class EtlCommitUnknown(EtlError):
    def __init__(self) -> None:
        super().__init__(
            "ETL_COMMIT_UNCERTAIN",
            "Không xác định kết quả commit; phiên ETL cần reconciliation.",
        )


class EtlRunNotFound(EtlError):
    def __init__(self) -> None:
        super().__init__(
            "ETL_RUN_NOT_FOUND",
            "Không tìm thấy phiên ETL.",
            status.HTTP_404_NOT_FOUND,
        )
