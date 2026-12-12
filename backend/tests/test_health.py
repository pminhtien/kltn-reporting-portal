"""Kiểm thử contract bằng kết nối giả lập, không kết nối hay ghi CSDL thật."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.main import app
from app.modules.health import service
from app.modules.health.expected import REQUIRED_PROCEDURES, REQUIRED_TABLES, SCHEMAS
from app.core.database import DatabaseNotConfigured


class FakeResult:
    def __init__(self, data):
        self.data = data

    def mappings(self):
        return self

    def one(self):
        return self.data[0]

    def scalars(self):
        return iter(self.data)

    def all(self):
        return self.data


class FakeConnection:
    def __init__(self, *, name="kltn_sim", read_only=True,
                 schemas=SCHEMAS, omit=None, extra_table=False, fail_metadata=False):
        self.name, self.read_only, self.schemas = name, read_only, schemas
        self.omit, self.extra_table = omit, extra_table
        self.fail_metadata = fail_metadata
        self.queries = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, statement):
        sql = str(statement).strip()
        assert sql.upper().startswith("SELECT"), "Health check chỉ được SELECT"
        self.queries.append(sql)
        if statement is service.IDENTITY_SQL:
            return FakeResult([{"database_name": self.name, "read_only": self.read_only}])
        if self.fail_metadata:
            raise OperationalError("secret DSN", {}, Exception("secret-password"))
        if statement is service.SCHEMA_SQL:
            return FakeResult(list(self.schemas))
        if statement is service.TABLE_SQL:
            rows = [(s, n) for s in self.schemas for n in REQUIRED_TABLES[s]
                    if (s, n) != self.omit]
            if self.extra_table:
                rows.append(("oltp", "extra_table"))
            return FakeResult(rows)
        if statement is service.PROCEDURE_SQL:
            return FakeResult([(s, n) for s in self.schemas for n in REQUIRED_PROCEDURES[s]
                               if (s, n) != self.omit])
        raise AssertionError("Truy vấn ngoài danh sách cố định")


class FakeEngine:
    def __init__(self, connection):
        self.connection = connection

    def connect(self):
        return self.connection


@pytest.fixture
def client():
    return TestClient(app)


def setup_probe(monkeypatch, **kwargs):
    connection = FakeConnection(**kwargs)
    monkeypatch.setattr(service, "get_engine", lambda: FakeEngine(connection))
    return connection


def test_liveness_never_calls_database(client, monkeypatch):
    def forbidden():
        pytest.fail("Liveness không được gọi DB")
    monkeypatch.setattr(service, "get_engine", forbidden)
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}
    assert response.headers["cache-control"] == "no-store"


def test_ready_counts_live_metadata_and_allows_extra_objects(client, monkeypatch):
    conn = setup_probe(monkeypatch, extra_table=True)
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["database"] == {"connected": True, "name": "kltn_sim", "read_only": True}
    assert data["error_code"] is None
    assert [(x["name"], x["table_count"], x["procedure_count"]) for x in data["schemas"]] == [
        ("oltp", 25, 0), ("datamart", 10, 0), ("etl", 0, 5),
    ]
    assert len(conn.queries) == 4


@pytest.mark.parametrize("kwargs,code,connected", [
    ({"name": "other_db"}, "WRONG_DATABASE", True),
    ({"read_only": False}, "READ_ONLY_REQUIRED", True),
    ({"schemas": ("oltp", "datamart")}, "REQUIRED_OBJECTS_MISSING", True),
    ({"omit": ("etl", "load_all_months")}, "REQUIRED_OBJECTS_MISSING", True),
    ({"omit": ("oltp", "loan_contract")}, "REQUIRED_OBJECTS_MISSING", True),
    ({"fail_metadata": True}, "DB_CHECK_FAILED", True),
])
def test_not_ready_cases(client, monkeypatch, kwargs, code, connected):
    connection = setup_probe(monkeypatch, **kwargs)
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["error_code"] == code
    assert response.json()["database"]["connected"] is connected
    assert "secret" not in response.text
    if code in ("WRONG_DATABASE", "READ_ONLY_REQUIRED"):
        assert len(connection.queries) == 1


def test_connection_failure_sanitized(client, monkeypatch):
    def broken():
        raise OperationalError("postgresql://user:secret@localhost/db", {}, Exception("secret"))
    monkeypatch.setattr(service, "get_engine", broken)
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["error_code"] == "DB_CONNECTION_FAILED"
    assert response.json()["database"]["connected"] is False
    assert "secret" not in response.text
    assert client.get("/api/v1/health/live").status_code == 200


def test_not_configured_is_unknown(client, monkeypatch):
    def not_configured():
        raise DatabaseNotConfigured()
    monkeypatch.setattr(service, "get_engine", not_configured)
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["error_code"] == "DB_NOT_CONFIGURED"
    assert response.json()["database"]["connected"] is None


def test_driver_unavailable(client, monkeypatch):
    def unavailable():
        raise ImportError("secret details")
    monkeypatch.setattr(service, "get_engine", unavailable)
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["error_code"] == "DB_DRIVER_UNAVAILABLE"
    assert "secret" not in response.text


def test_no_write_routes(client):
    for url in ("/api/v1/health/live", "/api/v1/health/ready"):
        assert client.post(url).status_code == 405


def test_engine_enforces_read_only_and_timeouts(monkeypatch):
    from app.core import database as database_module
    from app.core.config import Settings

    captured = {}
    settings = Settings(_env_file=None, db_user="test_reader", db_password="test:@/#")
    monkeypatch.setattr(database_module, "get_settings", lambda: settings)

    def fake_create_engine(url, **kwargs):
        captured.update(kwargs)
        captured["url"] = url
        return object()

    database_module.get_engine.cache_clear()
    monkeypatch.setattr(database_module, "create_engine", fake_create_engine)
    try:
        database_module.get_engine()
        assert captured["url"].drivername == "postgresql+psycopg"
        assert captured["url"].password == "test:@/#"
        assert captured["connect_args"]["connect_timeout"] == 5
        assert "default_transaction_read_only=on" in captured["connect_args"]["options"]
        assert "statement_timeout=3000" in captured["connect_args"]["options"]
        assert "lock_timeout=2000" in captured["connect_args"]["options"]
        assert captured["pool_timeout"] == 5
        assert captured["hide_parameters"] is True
    finally:
        database_module.get_engine.cache_clear()


def test_unexpected_failure_sanitized(client, monkeypatch):
    def broken():
        raise RuntimeError("internal configuration secret-password")
    monkeypatch.setattr(service, "get_engine", broken)
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["error_code"] == "DB_CHECK_FAILED"
    assert "secret-password" not in response.text
