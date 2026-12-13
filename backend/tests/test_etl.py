from datetime import date, datetime, timezone
from typing import Any
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError, OperationalError

from app.modules.etl.errors import (
    EtlAlreadyRunning,
    EtlCommitUnknown,
    EtlConnectionError,
    EtlExecutionFailed,
    EtlDatabaseConfigurationError,
    EtlRunNotFound,
    EtlWrongDatabase,
)
from app.main import app
from app.modules.etl.execution import EtlExecutionService
from app.modules.etl.preconditions import (
    EtlPreconditionService,
    normalize_request,
)
from app.modules.etl.quality import EtlQualityService
from app.modules.etl.schemas import (
    EtlRunDetail,
    EtlRunRequest,
    EtlValidationCheck,
)
from app.modules.etl.repository import EtlRunRepository
from app.modules.etl import service as etl_service_module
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
        self.transaction: FakeConnectionTransaction | None = None
        self.commit_error: OperationalError | None = None

    def execute(self, statement: Any, params: dict[str, object] | None = None) -> FakeResult:
        sql = str(statement)
        self.calls.append(sql)
        if "current_database()" in sql:
            return FakeResult(self.database)
        if "pg_try_advisory_xact_lock" in sql:
            return FakeResult(self.lock_acquired)
        if "pg_try_advisory_lock" in sql:
            return FakeResult(self.lock_acquired)
        if "pg_advisory_unlock" in sql:
            return FakeResult(True)
        if "CALL etl.load_all_months" in sql:
            return FakeResult(None)
        raise AssertionError("Unexpected SQL")

    def begin(self) -> "FakeConnectionTransaction":
        self.transaction = FakeConnectionTransaction()
        self.transaction.commit_error = self.commit_error
        return self.transaction

    def close(self) -> None:
        return None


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

    def commit(self) -> None:
        self.committed = True


class FakeConnectionTransaction:
    def __init__(self) -> None:
        self.committed = False
        self.rolled_back = False
        self.commit_error: OperationalError | None = None

    def __enter__(self) -> "FakeConnectionTransaction":
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        if exc_type is None:
            self.committed = True
        else:
            self.rolled_back = True
        return False

    def commit(self) -> None:
        if self.commit_error is not None:
            raise self.commit_error
        self.committed = True


class FakeEngine:
    def __init__(self, connection: FakeConnection) -> None:
        self.connection = connection
        self.transaction = FakeTransaction(connection)

    def begin(self) -> FakeTransaction:
        return self.transaction

    def connect(self) -> FakeConnection:
        return self.connection


class RealTransactionAdapter:
    def __init__(self, connection: Any, events: list[str]) -> None:
        self._connection = connection
        self.events = events
        self.invalidated = False

    def execute(
        self,
        statement: Any,
        params: dict[str, object] | None = None,
    ) -> FakeResult:
        sql = str(statement)
        if "pg_try_advisory_lock" in sql:
            self.events.append("lock")
            self._connection.execute(text("SELECT 1"))
            return FakeResult(True)
        if "current_database()" in sql:
            self.events.append("database")
            self._connection.execute(text("SELECT 'kltn_sim'"))
            return FakeResult("kltn_sim")
        if "CALL etl.load_all_months" in sql:
            self.events.append("call")
            self._connection.execute(text("SELECT 1"))
            return FakeResult(None)
        if "pg_advisory_unlock" in sql:
            self.events.append("unlock")
            self._connection.execute(text("SELECT 1"))
            return FakeResult(True)
        raise AssertionError("Unexpected SQL")

    def begin(self) -> Any:
        return self._connection.begin()

    def invalidate(self) -> None:
        self.invalidated = True
        self._connection.invalidate()

    def close(self) -> None:
        self._connection.close()


class RealTransactionEngine:
    def __init__(self, connection: Any, events: list[str]) -> None:
        self.adapter = RealTransactionAdapter(connection, events)

    def connect(self) -> RealTransactionAdapter:
        return self.adapter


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
    repository.release_advisory_lock.side_effect = (
        EtlRunRepository(MagicMock()).release_advisory_lock
    )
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


def test_repository_write_checks_database_before_dml() -> None:
    engine = MagicMock()
    connection = MagicMock()
    engine.begin.return_value.__enter__.return_value = connection
    current_db = MagicMock()
    current_db.scalar_one.return_value = "kltn_sim"
    connection.execute.side_effect = [current_db, MagicMock()]
    repository = EtlRunRepository(engine)

    repository._write(
        text("UPDATE etl.etl_run SET status='FAILED'"),
        {},
    )

    assert "current_database()" in str(connection.execute.call_args_list[0].args[0])


def test_release_advisory_lock_false_invalidates_connection() -> None:
    connection = MagicMock()
    unlocked = MagicMock()
    unlocked.scalar_one.return_value = False
    connection.execute.return_value = unlocked
    repository = EtlRunRepository(MagicMock())

    assert repository.release_advisory_lock(connection) is False
    connection.invalidate.assert_called_once()


def test_release_advisory_lock_error_invalidates_connection() -> None:
    connection = MagicMock()
    connection.execute.side_effect = OperationalError(
        "secret DSN",
        {},
        Exception("secret"),
    )
    repository = EtlRunRepository(MagicMock())

    assert repository.release_advisory_lock(connection) is False
    connection.invalidate.assert_called_once()


def test_reconcile_does_not_mark_failed_when_lock_held() -> None:
    engine = MagicMock()
    connection = MagicMock()
    engine.connect.return_value = connection
    connection.begin.return_value.__enter__.return_value = connection
    current_db = MagicMock()
    current_db.scalar_one.return_value = "kltn_sim"
    lock = MagicMock()
    lock.scalar_one.return_value = False
    connection.execute.side_effect = [current_db, lock]
    repository = EtlRunRepository(engine)

    assert repository.reconcile_interrupted(120) == 0
    assert connection.execute.call_count == 2


def test_reconcile_marks_stale_run_only_after_lock_acquired() -> None:
    engine = MagicMock()
    connection = MagicMock()
    engine.connect.return_value = connection
    connection.begin.return_value.__enter__.return_value = connection
    current_db = MagicMock()
    current_db.scalar_one.return_value = "kltn_sim"
    lock = MagicMock()
    lock.scalar_one.return_value = True
    update = MagicMock()
    update.fetchall.return_value = [("run-id",)]
    unlock = MagicMock()
    unlock.scalar_one.return_value = True
    connection.execute.side_effect = [
        current_db,
        lock,
        update,
        unlock,
    ]
    repository = EtlRunRepository(engine)

    assert repository.reconcile_interrupted(120) == 1
    assert "UPDATE etl.etl_run" in str(connection.execute.call_args_list[2].args[0])
    assert "status IN ('PENDING', 'RUNNING')" in str(
        connection.execute.call_args_list[2].args[0]
    )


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


def test_get_runs_does_not_reconcile() -> None:
    settings = MagicMock()
    settings.etl_default_from_month = date(2025, 1, 1)
    settings.etl_default_to_month = date(2026, 10, 1)
    service = EtlService(FakeEngine(FakeConnection()), settings)
    repository = MagicMock()
    repository.history_tables_exist.return_value = True
    repository.list_runs.return_value = ([], 0)
    service._repository = repository

    result = service.runs(1, 20, None)

    assert result.total == 0
    repository.reconcile_interrupted.assert_not_called()


def test_run_id_not_found_returns_specific_error() -> None:
    settings = MagicMock()
    service = EtlService(FakeEngine(FakeConnection()), settings)
    repository = MagicMock()
    repository.history_tables_exist.return_value = True
    repository.get_run.return_value = None
    service._repository = repository

    with pytest.raises(EtlRunNotFound):
        service.run(UUID("11111111-1111-1111-1111-111111111111"))


def test_run_id_not_found_maps_to_http_404() -> None:
    service = MagicMock()
    service.run.side_effect = EtlRunNotFound()
    app.dependency_overrides[get_etl_service] = lambda: service
    client = TestClient(app)
    try:
        response = client.get("/api/v1/etl/runs/11111111-1111-1111-1111-111111111111")
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "ETL_RUN_NOT_FOUND"
    finally:
        app.dependency_overrides.clear()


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


def test_etl_dependency_maps_missing_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing_engine() -> Any:
        raise database_module.DatabaseNotConfigured()

    monkeypatch.setattr(etl_service_module, "get_etl_engine", missing_engine)
    with pytest.raises(EtlDatabaseConfigurationError):
        get_etl_service()


def test_dependency_etl_error_maps_to_http_response() -> None:
    def missing_config() -> Any:
        raise EtlDatabaseConfigurationError()

    app.dependency_overrides[get_etl_service] = missing_config
    client = TestClient(app)
    try:
        response = client.get("/api/v1/etl/overview")
        assert response.status_code == 503
        assert response.json()["detail"]["code"] == "ETL_DB_CONFIGURATION_INVALID"
    finally:
        app.dependency_overrides.clear()


def test_execution_commits_and_records_success() -> None:
    connection = FakeConnection()
    engine = FakeEngine(connection)
    repository = MagicMock()
    repository.mark_running.return_value = datetime.now(timezone.utc)
    quality = MagicMock()

    def quality_runs_before_unlock(*args: Any) -> None:
        assert "pg_advisory_unlock" not in connection.calls

    quality.run.side_effect = quality_runs_before_unlock
    service = EtlExecutionService(engine, repository, quality)

    run_id = service.execute(
        "USER_4",
        EtlRunRequest(run_type="SINGLE_MONTH", month=date(2025, 1, 1)),
        date(2025, 1, 31),
        date(2025, 1, 31),
    )

    assert isinstance(run_id, UUID)
    assert connection.transaction is not None
    assert connection.transaction.committed
    assert not connection.transaction.rolled_back
    repository.mark_success_on_connection.assert_called_once()
    quality.run.assert_called_once()


def test_real_sqlalchemy_autobegin_does_not_break_lifecycle() -> None:
    sqlalchemy_engine = create_engine("sqlite://")
    actual_connection = sqlalchemy_engine.connect()
    events: list[str] = []
    engine = RealTransactionEngine(actual_connection, events)
    repository = MagicMock()
    repository.release_advisory_lock.side_effect = (
        EtlRunRepository(MagicMock()).release_advisory_lock
    )
    quality = MagicMock()
    service = EtlExecutionService(engine, repository, quality)

    run_id = service.execute(
        "USER_4",
        EtlRunRequest(run_type="SINGLE_MONTH", month=date(2025, 1, 1)),
        date(2025, 1, 31),
        date(2025, 1, 31),
    )

    assert isinstance(run_id, UUID)
    assert events == ["lock", "database", "call", "unlock"]
    repository.create_run.assert_called_once()
    repository.mark_running.assert_called_once()
    repository.mark_success_on_connection.assert_called_once()
    quality.run.assert_called_once()


def test_lock_is_acquired_before_run_creation() -> None:
    connection = FakeConnection()
    engine = FakeEngine(connection)
    events: list[str] = []
    repository = MagicMock()
    repository.create_run.side_effect = lambda *args, **kwargs: events.append("create")
    repository.mark_running.side_effect = lambda *args, **kwargs: events.append("running")
    quality = MagicMock()
    service = EtlExecutionService(engine, repository, quality)

    original_execute = connection.execute

    def record_execute(statement: Any, params: dict[str, object] | None = None) -> FakeResult:
        if "pg_try_advisory_lock" in str(statement):
            events.append("lock")
        return original_execute(statement, params)

    connection.execute = record_execute
    service.execute(
        "USER_4",
        EtlRunRequest(run_type="SINGLE_MONTH", month=date(2025, 1, 1)),
        date(2025, 1, 31),
        date(2025, 1, 31),
    )

    assert events[:3] == ["lock", "create", "running"]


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
            raise DBAPIError("secret SQL", {}, Exception("secret"))
        return original_execute(statement, params)

    connection.execute = fail_call

    with pytest.raises(EtlExecutionFailed):
        service.execute(
            "USER_4",
            EtlRunRequest(run_type="SINGLE_MONTH", month=date(2025, 1, 1)),
            date(2025, 1, 31),
            date(2025, 1, 31),
        )

    assert connection.transaction is not None
    assert connection.transaction.rolled_back
    repository.mark_failed.assert_called_once()
    quality.run.assert_not_called()


def test_commit_uncertain_does_not_mark_failed() -> None:
    connection = FakeConnection()
    engine = FakeEngine(connection)
    repository = MagicMock()
    repository.mark_running.return_value = datetime.now(timezone.utc)
    quality = MagicMock()
    service = EtlExecutionService(engine, repository, quality)
    connection.commit_error = OperationalError(
        "secret DSN",
        {},
        Exception("secret"),
    )

    with pytest.raises(EtlCommitUnknown):
        service.execute(
            "USER_4",
            EtlRunRequest(run_type="SINGLE_MONTH", month=date(2025, 1, 1)),
            date(2025, 1, 31),
            date(2025, 1, 31),
        )

    repository.mark_failed.assert_not_called()
    quality.run.assert_not_called()


def test_execution_connection_error_is_distinct() -> None:
    connection = FakeConnection()
    engine = FakeEngine(connection)
    repository = MagicMock()
    repository.mark_running.return_value = datetime.now(timezone.utc)
    quality = MagicMock()
    service = EtlExecutionService(engine, repository, quality)

    original_execute = connection.execute

    def fail_connection(statement: Any, params: dict[str, object] | None = None) -> FakeResult:
        sql = str(statement)
        if "pg_try_advisory_lock" in sql:
            raise OperationalError("secret DSN", {}, Exception("secret"))
        return original_execute(statement, params)

    connection.execute = fail_connection

    with pytest.raises(EtlConnectionError):
        service.execute(
            "USER_4",
            EtlRunRequest(run_type="SINGLE_MONTH", month=date(2025, 1, 1)),
            date(2025, 1, 31),
            date(2025, 1, 31),
        )

    repository.mark_failed.assert_called_once()
    quality.run.assert_not_called()


def test_quality_failure_does_not_change_execution_success() -> None:
    connection = FakeConnection()
    engine = FakeEngine(connection)
    repository = MagicMock()
    repository.mark_running.return_value = datetime.now(timezone.utc)
    quality = MagicMock()
    quality.run.side_effect = OperationalError(
        "secret DSN",
        {},
        Exception("secret"),
    )
    service = EtlExecutionService(engine, repository, quality)

    run_id = service.execute(
        "USER_4",
        EtlRunRequest(run_type="SINGLE_MONTH", month=date(2025, 1, 1)),
        date(2025, 1, 31),
        date(2025, 1, 31),
    )

    assert isinstance(run_id, UUID)
    repository.mark_success_on_connection.assert_called_once()
    repository.update_quality.assert_called_once_with(run_id, "FAILED")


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


def test_permissions_check_requires_schema_procedure_table_and_sequence() -> None:
    engine = MagicMock()
    connection = MagicMock()
    engine.begin.return_value.__enter__.return_value = connection
    result = MagicMock()
    result.mappings.return_value.one.return_value = {
        "schema_ok": True,
        "procedure_ok": True,
        "table_ok": True,
        "sequence_ok": True,
    }
    connection.execute.return_value = result

    check = EtlPreconditionService(
        engine,
        MagicMock(),
    ).check_permissions()

    assert check.status == "PASSED"
    sql = str(connection.execute.call_args.args[0])
    assert "has_schema_privilege" in sql
    assert "has_function_privilege" in sql
    assert "has_table_privilege" in sql
    assert "has_sequence_privilege" in sql


def test_input_data_is_checked_for_each_period() -> None:
    engine = MagicMock()
    connection = MagicMock()
    engine.begin.return_value.__enter__.return_value = connection
    connection.execute.return_value.scalar_one.side_effect = [0, 1]

    checks = EtlPreconditionService(
        engine,
        MagicMock(),
    ).check_input_data(
        date(2025, 1, 31),
        date(2025, 2, 28),
    )

    assert [check.status for check in checks] == ["PASSED", "FAILED"]
    assert connection.execute.call_count == 2
    assert connection.execute.call_args_list[0].args[1]["period_end"] == date(
        2025,
        1,
        31,
    )
    assert connection.execute.call_args_list[1].args[1]["period_end"] == date(
        2025,
        2,
        28,
    )


def test_quality_foreign_key_check_detects_missing_reference() -> None:
    engine = MagicMock()
    connection = MagicMock()
    engine.begin.return_value.__enter__.return_value = connection
    result = MagicMock()
    result.mappings.return_value.all.return_value = [
        {
            "target_object": "datamart.fact_disbursement_monthly",
            "missing_count": 1,
        },
        {
            "target_object": "datamart.fact_contract_monthly",
            "missing_count": 0,
        },
        {
            "target_object": "datamart.fact_qtdnd_monthly",
            "missing_count": 0,
        },
    ]
    connection.execute.return_value = result

    checks = EtlQualityService(engine, MagicMock())._foreign_key_checks(
        date(2025, 1, 31)
    )

    assert [check.status for check in checks] == ["FAILED", "PASSED", "PASSED"]
    assert checks[0].check_code == "FACT_FOREIGN_KEYS"
    sql = str(connection.execute.call_args.args[0])
    assert "dim_loan_disbursement" in sql
    assert "dim_loan_contract" in sql
    assert "dim_customer" in sql
    assert "dim_branch" in sql
    assert "dim_loan_product" in sql
    assert "dim_debt_group" in sql


def test_quality_period_count_accepts_no_fact_period() -> None:
    engine = MagicMock()
    connection = MagicMock()
    engine.begin.return_value.__enter__.return_value = connection
    result = MagicMock()
    result.mappings.return_value.all.return_value = [
        {
            "target_object": "datamart.fact_disbursement_monthly",
            "actual_count": 0,
            "expected_count": 0,
        },
        {
            "target_object": "datamart.fact_contract_monthly",
            "actual_count": 0,
            "expected_count": 0,
        },
        {
            "target_object": "datamart.fact_qtdnd_monthly",
            "actual_count": 0,
            "expected_count": 0,
        },
    ]
    connection.execute.return_value = result

    checks = EtlQualityService(engine, MagicMock())._period_counts(
        date(2025, 1, 31),
        date(2025, 1, 31),
    )

    assert all(check.status == "PASSED" for check in checks)


def test_missing_objects_skip_permission_check() -> None:
    settings = MagicMock()
    service = EtlPreconditionService(FakeEngine(FakeConnection()), MagicMock())
    service.check_database = MagicMock(return_value=MagicMock(status="PASSED"))
    service.check_objects = MagicMock(return_value=[
        EtlValidationCheck(
            code="REQUIRED_OBJECTS",
            status="FAILED",
            message="Thiếu object.",
        )
    ])
    service.check_history = MagicMock(return_value=MagicMock(status="PASSED"))
    service.check_permissions = MagicMock()
    service.check_concurrency = MagicMock(return_value=MagicMock(status="PASSED"))

    checks, missing = service.validate(
        date(2025, 1, 31),
        date(2025, 1, 31),
    )

    assert "REQUIRED_OBJECTS" in [check.code for check in checks]
    assert missing == ["REQUIRED_OBJECTS"]
    service.check_permissions.assert_not_called()
