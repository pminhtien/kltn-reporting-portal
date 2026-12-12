import logging
from collections import Counter

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import DatabaseNotConfigured, get_engine
from app.modules.health.expected import (
    EXPECTED_DATABASE, REQUIRED_PROCEDURES, REQUIRED_TABLES, SCHEMAS,
)
from app.modules.health.schemas import (
    DatabaseHealth, ErrorCode, ReadinessResponse, SchemaHealth,
)

logger = logging.getLogger(__name__)

# Các câu SQL cố định, chỉ đọc metadata. Không nhận SQL tùy ý từ client.
IDENTITY_SQL = text("""
    SELECT current_database() AS database_name,
           current_setting('transaction_read_only') = 'on' AS read_only
""")
SCHEMA_SQL = text("""
    SELECT schema_name FROM information_schema.schemata
    WHERE schema_name IN ('oltp', 'datamart', 'etl')
""")
TABLE_SQL = text("""
    SELECT table_schema, table_name FROM information_schema.tables
    WHERE table_schema IN ('oltp', 'datamart', 'etl')
      AND table_type = 'BASE TABLE'
""")
PROCEDURE_SQL = text("""
    SELECT routine_schema, routine_name FROM information_schema.routines
    WHERE routine_schema IN ('oltp', 'datamart', 'etl')
      AND routine_type = 'PROCEDURE'
""")


def failure(code: ErrorCode, database: DatabaseHealth,
            schemas: list[SchemaHealth] | None = None) -> ReadinessResponse:
    # Chỉ log mã lỗi cố định; không log exception, DSN hoặc dữ liệu truy vấn.
    logger.warning("Health check not ready: %s", code)
    return ReadinessResponse(
        status="not_ready", database=database,
        schemas=schemas or [], error_code=code,
    )


def check_database() -> ReadinessResponse:
    database = DatabaseHealth()
    try:
        engine = get_engine()
        # SQLAlchemy tự mở transaction; đóng kết nối sẽ rollback/reset pool.
        # Kiểm tra chế độ chỉ đọc trước khi thực hiện các truy vấn metadata.
        with engine.connect() as connection:
            database.connected = True
            identity = connection.execute(IDENTITY_SQL).mappings().one()
            database.name = identity["database_name"]
            database.read_only = bool(identity["read_only"])
            if database.name != EXPECTED_DATABASE:
                return failure("WRONG_DATABASE", database)
            if not database.read_only:
                return failure("READ_ONLY_REQUIRED", database)

            visible_schemas = set(connection.execute(SCHEMA_SQL).scalars())
            table_rows = list(connection.execute(TABLE_SQL).all())
            procedure_rows = list(connection.execute(PROCEDURE_SQL).all())

        # Đếm số đối tượng nhìn thấy theo quyền hiện tại, không giả lập theo dump.
        # Routine quá tải tên vẫn được đếm riêng; kiểm tra bắt buộc theo tên.
        table_counts = Counter(row[0] for row in table_rows)
        proc_counts = Counter(row[0] for row in procedure_rows)
        tables = {(schema, name) for schema, name in table_rows}
        procedures = {(schema, name) for schema, name in procedure_rows}
        schemas = []
        for schema in SCHEMAS:
            missing = [f"table:{name}" for name in REQUIRED_TABLES[schema]
                       if (schema, name) not in tables]
            missing += [f"procedure:{name}" for name in REQUIRED_PROCEDURES[schema]
                        if (schema, name) not in procedures]
            schemas.append(SchemaHealth(
                name=schema, exists=schema in visible_schemas,
                table_count=table_counts[schema],
                procedure_count=proc_counts[schema], missing_objects=missing,
            ))
        if any(not item.exists or item.missing_objects for item in schemas):
            return failure("REQUIRED_OBJECTS_MISSING", database, schemas)
        return ReadinessResponse(status="ready", database=database, schemas=schemas)
    except DatabaseNotConfigured:
        return failure("DB_NOT_CONFIGURED", database)
    except ImportError:
        return failure("DB_DRIVER_UNAVAILABLE", database)
    except SQLAlchemyError:
        if database.connected is True:
            return failure("DB_CHECK_FAILED", database)
        database.connected = False
        return failure("DB_CONNECTION_FAILED", database)
    except Exception:
        # Không đưa bất kỳ thông báo ngoại lệ thô nào về frontend.
        return failure("DB_CHECK_FAILED", database)
