from fastapi import FastAPI, HTTPException
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.requests import Request
from fastapi.responses import JSONResponse, Response


SOURCE_DATA_PREFIX = "/api/v1/source-data"


class SourceDataError(Exception):
    """Lỗi nghiệp vụ dữ liệu nguồn đã được phân loại."""


class SourceDataNotFoundError(SourceDataError):
    pass


class SourceDataQueryError(SourceDataError):
    pass


class SourceDataTimeoutError(SourceDataError):
    pass


class SourceDataCancelledError(SourceDataError):
    pass


class SourceDataConnectionError(SourceDataError):
    pass


async def source_data_http_exception_handler(
    request: Request,
    exc: Exception,
) -> Response:
    if not isinstance(exc, HTTPException):
        return JSONResponse(
            status_code=500,
            content={
                "detail": {
                    "code": "HTTP_ERROR",
                    "message": "Yêu cầu không thể xử lý.",
                }
            },
        )
    if not request.url.path.startswith(SOURCE_DATA_PREFIX):
        return await http_exception_handler(request, exc)
    if isinstance(exc.detail, dict):
        detail = exc.detail
    else:
        detail = {
            "code": "HTTP_ERROR",
            "message": "Yêu cầu không thể xử lý.",
        }
    return JSONResponse(status_code=exc.status_code, content={"detail": detail})


async def source_data_validation_handler(
    request: Request,
    exc: Exception,
) -> Response:
    if not isinstance(exc, RequestValidationError):
        return JSONResponse(
            status_code=500,
            content={
                "detail": {
                    "code": "VALIDATION_ERROR",
                    "message": "Dữ liệu đầu vào không hợp lệ.",
                }
            },
        )
    if not request.url.path.startswith(SOURCE_DATA_PREFIX):
        return await request_validation_exception_handler(request, exc)
    errors = [
        {
            "loc": [str(part) for part in error.get("loc", ())],
            "msg": error.get("msg", "Giá trị không hợp lệ."),
            "type": error.get("type", "validation_error"),
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={
            "detail": {
                "code": "VALIDATION_ERROR",
                "message": "Dữ liệu đầu vào không hợp lệ.",
                "errors": errors,
            }
        },
    )


def register_source_data_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(HTTPException, source_data_http_exception_handler)
    app.add_exception_handler(
        RequestValidationError,
        source_data_validation_handler,
    )
