from datetime import date, datetime, timezone
from typing import Any
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.modules.etl.errors import (
    EtlAlreadyRunning,
    EtlExecutionFailed,
    EtlWrongDatabase,
)
from app.main import app
from app.modules.etl.execution import EtlExecutionService
from app.modules.etl.preconditions import (
    EtlPreconditionService,
    normalize_request,
)
from app.modules.etl.schemas import EtlRunDetail, EtlRunRequest
from app.modules.etl.service import EtlService, get_etl_service
from app.core import database as database_module
from app.core.config import Settings


class FakeResult:
    def __init__(self, value: Any) -> None:
        self.value = value

    def scalar_one(self) -> Any:
        return self.value


class FakeConnection:
    def __init__(self, *, database: str = "kltn_sim", lock_acquired: bool = True) -> None:
        self.database = database
        self.lock_acquired = lock_acquired
        self.calls: list[str] = []

    def execute(self, statement: Any, params: dict[str, object] | None = None) -> FakeResult:
        sql = str(statement)
        self.calls.append(sql)
        if "current_database()" in sql:
            return FakeResult(self.database)
        if "pg_try_advisory_xact_lock" in sql:
            return FakeResult(self.lock_acquired)
        if "CALL etl.load_all_months" in sql:
            return FakeResult(None)
        raise AssertionError("Unexpected SQL")


class FakeTransaction:
    def __init__(self, connection: FakeConnection) -> None:
        self.connection = connection
        self.committed = False
        self.rolled_back = False

    def __enter__(self) -> FakeConnection:
        return self.connection

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        if exc_type is None:
            self.committed = True
        else:
            self.rolled_back = True
        return False


class FakeEngine:
    def __init__(self, connection: FakeConnection) -> None:
        self.connection = connection
        self.transaction = FakeTransaction(connection)

    def begin(self) -> FakeTransaction:
        return self.transaction


def test_normalize_request_month_range_and_all() -> None:
    settings = MagicMock()
    settings.etl_default_from_month = date(2025, 1, 1)
    settings.etl_default_to_month = date(2026, 10, 1)

    assert normalize_request(
        EtlRunRequest(
            run_type="MONTH_RANGE",
            from_month=date(2025, 1, 15),
            to_month=date(2025, 3, 1),
        ),
        settings,
    ) == (date(2025, 1, 31), date(2025, 3, 31))

    assert normalize_request(
        EtlRunRequest(run_type="ALL_DATA"),
        settings,
    ) == (date(2025, 1, 31), date(2026, 10, 31))


def test_normalize_request_rejects_invalid_range() -> None:
    settings = MagicMock()
    settings.etl_default_from_month = date(2025, 1, 1)
    settings.etl_default_to_month = date(2026, 10, 1)
    with pytest.raises(ValueError):
        normalize_request(
            EtlRunRequest(
                run_type="MONTH_RANGE",
                from_month=date(2025, 4, 1),
                to_month=date(2025, 3, 1),
            ),
            settings,
        )


def test_wrong_database_is_rejected() -> None:
    engine = FakeEngine(FakeConnection(database="postgres"))
    repository = MagicMock()
    service = EtlPreconditionService(engine, repository)
    with pytest.raises(EtlWrongDatabase):
        service.check_database()


def test_history_missing_is_reported() -> None:
    repository = MagicMock()
    repository.history_tables_exist.return_value = False
    service = EtlPreconditionService(FakeEngine(FakeConnection()), repository)
    check = service.check_history()
    assert check.status == "FAILED"
    assert check.code == "HISTORY_TABLES"


def test_etl_demo_route_does_not_require_auth() -> None:
    service = MagicMock()
    service.execute.return_value = EtlRunDetail(
        run_id="11111111-1111-1111-1111-111111111111",
        actor_id="USER_4",
        run_type="SINGLE_MONTH",
        status="SUCCESS",
        first_month_end=date(2025, 1, 31),
        last_month_end=date(2025, 1, 31),
        procedure_name="etl.load_all_months",
        current_step=None,
        started_at=None,
        finished_at=None,
        duration_ms=10,
        error_code=None,
        error_message=None,
        quality_status="PASSED",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    app.dependency_overrides[get_etl_service] = lambda: service
    client = TestClient(app)
    try:
        response = client.post(
            "/api/v1/etl/runs",
            json={"run_type": "SINGLE_MONTH", "month": "2025-01-01"},
        )
        assert response.status_code == 200
        service.execute.assert_called_once()
        assert service.execute.call_args.args[0] == "USER_4"
    finally:
        app.dependency_overrides.clear()


def test_validate_response_uses_precondition_checks() -> None:
    settings = MagicMock()
    settings.etl_default_from_month = date(2025, 1, 1)
    settings.etl_default_to_month = date(2026, 10, 1)
    service = EtlService(FakeEngine(FakeConnection()), settings)
    service._preconditions.validate = MagicMock(return_value=([
        {
            "code": "DATABASE",
            "status": "PASSED",
            "message": "OK",
        }
    ], []))
    response = service.validate(EtlRunRequest(run_type="ALL_DATA"))
    assert response.valid is True
    assert response.checks[0].code == "DATABASE"


def test_etl_engine_rejects_postgres_and_enforces_read_write(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(
        _env_file=None,
        etl_db_user="postgres",
        etl_db_name="kltn_sim",
    )
    monkeypatch.setattr(database_module, "get_settings", lambda: settings)
    database_module.get_etl_engine.cache_clear()
    with pytest.raises(database_module.EtlDatabaseConfigurationError):
        database_module.get_etl_engine()

    settings = Settings(
        _env_file=None,
        etl_db_user="kltn_etl_executor",
        etl_db_password="test-password",
        etl_db_name="kltn_sim",
    )
    monkeypatch.setattr(database_module, "get_settings", lambda: settings)
    captured: dict[str, Any] = {}

    def fake_create_engine(url: Any, **kwargs: Any) -> object:
        captured["url"] = url
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(database_module, "create_engine", fake_create_engine)
    database_module.get_etl_engine.cache_clear()
    try:
        database_module.get_etl_engine()
        assert captured["url"].database == "kltn_sim"
        assert "default_transaction_read_only=off" in captured["connect_args"]["options"]
        assert "statement_timeout=300000" in captured["connect_args"]["options"]
    finally:
        database_module.get_etl_engine.cache_clear()


def test_execution_commits_and_records_success() -> None:
    connection = FakeConnection()
    engine = FakeEngine(connection)
    repository = MagicMock()
    repository.mark_running.return_value = datetime.now(timezone.utc)
    quality = MagicMock()
    service = EtlExecutionService(engine, repository, quality)

    run_id = service.execute(
        "USER_4",
        EtlRunRequest(run_type="SINGLE_MONTH", month=date(2025, 1, 1)),
        date(2025, 1, 31),
        date(2025, 1, 31),
    )

    assert isinstance(run_id, UUID)
    assert engine.transaction.committed
    assert not engine.transaction.rolled_back
    repository.mark_success.assert_called_once()
    quality.run.assert_called_once()


def test_execution_rolls_back_and_records_failure() -> None:
    connection = FakeConnection()
    engine = FakeEngine(connection)
    repository = MagicMock()
    repository.mark_running.return_value = datetime.now(timezone.utc)
    quality = MagicMock()
    service = EtlExecutionService(engine, repository, quality)

    original_execute = connection.execute

    def fail_call(statement: Any, params: dict[str, object] | None = None) -> FakeResult:
        sql = str(statement)
        if "CALL etl.load_all_months" in sql:
            raise OperationalError("secret DSN", {}, Exception("secret"))
        return original_execute(statement, params)

    connection.execute = fail_call

    with pytest.raises(EtlExecutionFailed):
        service.execute(
            "USER_4",
            EtlRunRequest(run_type="SINGLE_MONTH", month=date(2025, 1, 1)),
            date(2025, 1, 31),
            date(2025, 1, 31),
        )

    assert engine.transaction.rolled_back
    repository.mark_failed.assert_called_once()
    quality.run.assert_not_called()


def test_execution_rejects_concurrency() -> None:
    connection = FakeConnection(lock_acquired=False)
    engine = FakeEngine(connection)
    repository = MagicMock()
    repository.mark_running.return_value = datetime.now(timezone.utc)
    quality = MagicMock()
    service = EtlExecutionService(engine, repository, quality)

    with pytest.raises(EtlAlreadyRunning):
        service.execute(
            "USER_4",
            EtlRunRequest(run_type="SINGLE_MONTH", month=date(2025, 1, 1)),
            date(2025, 1, 31),
            date(2025, 1, 31),
        )

    repository.mark_failed.assert_called_once()
    quality.run.assert_not_called()
