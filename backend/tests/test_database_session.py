from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import OperationalError

from app.core import database
from typing import Any, cast

def _build_mock_session(current_db: str | None = "kltn_sim") -> MagicMock:
    session = MagicMock()
    scalar_result = MagicMock()
    scalar_result.scalar_one_or_none.return_value = current_db
    session.execute.side_effect = [MagicMock(), scalar_result]
    return session


def test_get_db_success_readonly_and_cleanup() -> None:
    mock_session = _build_mock_session("kltn_sim")
    mock_factory = MagicMock(return_value=mock_session)

    with (
        patch.object(database, "get_engine", return_value=MagicMock()),
        patch.object(database, "sessionmaker", return_value=mock_factory),
    ):
        gen = database.get_db()
        yielded = next(gen)
        assert yielded is mock_session

        executed_sql = [str(call.args[0]) for call in mock_session.execute.call_args_list]
        assert executed_sql == [
            "SET TRANSACTION READ ONLY",
            "SELECT current_database()",
        ]

        with pytest.raises(StopIteration):
            next(gen)

    mock_session.rollback.assert_called_once()
    mock_session.close.assert_called_once()


def test_get_db_wrong_database_returns_503_and_cleans_up() -> None:
    mock_session = _build_mock_session("postgres")
    mock_factory = MagicMock(return_value=mock_session)

    with (
        patch.object(database, "get_engine", return_value=MagicMock()),
        patch.object(database, "sessionmaker", return_value=mock_factory),
    ):
        gen = database.get_db()
        with pytest.raises(HTTPException) as exc_info:
            next(gen)

    assert exc_info.value.status_code == 503

    # assert exc_info.value.detail["code"] == "WRONG_DATABASE" # -> loi ban dau
    # sua lan 1:
    # detail = exc_info.value.detail
    # assert isinstance(detail, dict)
    # assert detail["code"] == "WRONG_DATABASE"
    #sua lan 2:
    # Kiểm tra cấu trúc dữ liệu thực tế của phản hồi lỗi
    assert isinstance(exc_info.value.detail, dict)

    # Chỉ định kiểu dữ liệu rõ ràng cho Pylance
    detail = cast(dict[str, Any], exc_info.value.detail)

    assert detail["code"] == "WRONG_DATABASE"

    assert "postgres" not in str(exc_info.value.detail)
    mock_session.rollback.assert_called_once()
    mock_session.close.assert_called_once()


def test_get_db_not_configured_returns_503() -> None:
    with patch.object(
        database,
        "get_engine",
        side_effect=database.DatabaseNotConfigured("missing env"),
    ):
        gen = database.get_db()
        with pytest.raises(HTTPException) as exc_info:
            next(gen)

    assert exc_info.value.status_code == 503

    # assert exc_info.value.detail["code"] == "DB_NOT_CONFIGURED" # -> loi ban dau
    #sua:
    # Kiểm tra cấu trúc dữ liệu thực tế của phản hồi lỗi
    assert isinstance(exc_info.value.detail, dict)

    # Chỉ định kiểu dữ liệu rõ ràng cho Pylance
    detail = cast(dict[str, Any], exc_info.value.detail)

    assert detail["code"] == "DB_NOT_CONFIGURED"


def test_get_db_driver_unavailable_returns_503() -> None:
    with patch.object(
        database,
        "get_engine",
        side_effect=ImportError("No module named 'psycopg'"),
    ):
        gen = database.get_db()
        with pytest.raises(HTTPException) as exc_info:
            next(gen)

    assert exc_info.value.status_code == 503
    # assert exc_info.value.detail["code"] == "DB_DRIVER_UNAVAILABLE" # -> loi ban dau
    #sua:
    # Kiểm tra cấu trúc dữ liệu thực tế của phản hồi lỗi
    assert isinstance(exc_info.value.detail, dict)

    # Chỉ định kiểu dữ liệu rõ ràng cho Pylance
    detail = cast(dict[str, Any], exc_info.value.detail)

    assert detail["code"] == "DB_DRIVER_UNAVAILABLE"


def test_get_db_connection_error_during_setup_returns_503_without_leaking_secret() -> None:
    mock_session = MagicMock()
    mock_session.execute.side_effect = OperationalError(
        "SET TRANSACTION READ ONLY",
        {},
        Exception("FATAL: password authentication failed for user 'secret_user' at 127.0.0.1"),
    )
    mock_factory = MagicMock(return_value=mock_session)

    with (
        patch.object(database, "get_engine", return_value=MagicMock()),
        patch.object(database, "sessionmaker", return_value=mock_factory),
    ):
        gen = database.get_db()
        with pytest.raises(HTTPException) as exc_info:
            next(gen)

    assert exc_info.value.status_code == 503
    # assert exc_info.value.detail["code"] == "DB_UNAVAILABLE" # -> loi ban dau
    #sua:
    # Kiểm tra cấu trúc dữ liệu thực tế của phản hồi lỗi
    assert isinstance(exc_info.value.detail, dict)

    # Chỉ định kiểu dữ liệu rõ ràng cho Pylance
    detail = cast(dict[str, Any], exc_info.value.detail)

    assert detail["code"] == "DB_UNAVAILABLE"

    assert "secret_user" not in str(exc_info.value.detail)
    assert "password" not in str(exc_info.value.detail).lower()
    mock_session.rollback.assert_called_once()
    mock_session.close.assert_called_once()


def test_get_db_preserves_downstream_exception_and_cleans_up() -> None:
    mock_session = _build_mock_session("kltn_sim")
    mock_session.rollback.side_effect = RuntimeError("cleanup rollback error")
    mock_factory = MagicMock(return_value=mock_session)

    with (
        patch.object(database, "get_engine", return_value=MagicMock()),
        patch.object(database, "sessionmaker", return_value=mock_factory),
    ):
        gen = database.get_db()
        next(gen)

        with pytest.raises(ValueError, match="downstream query error"):
            gen.throw(ValueError("downstream query error"))

    mock_session.rollback.assert_called_once()
    mock_session.close.assert_called_once()