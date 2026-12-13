from functools import lru_cache

from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine

from app.core.config import get_settings
from collections.abc import Generator
import logging

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

logger = logging.getLogger(__name__)
EXPECTED_DATABASE_NAME = "kltn_sim"

class DatabaseNotConfigured(Exception):
    """Chưa thiết lập tài khoản kết nối trên máy phát triển."""


class EtlDatabaseConfigurationError(Exception):
    """Cấu hình ETL không hợp lệ hoặc không phải kltn_sim."""


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    if not settings.db_user.strip():
        raise DatabaseNotConfigured()

    # URL.create xử lý đúng cả mật khẩu có ký tự đặc biệt; không ghi URL ra log.
    url = URL.create(
        drivername="postgresql+psycopg",
        username=settings.db_user,
        password=settings.db_password.get_secret_value(),
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
    )
    # Kết nối được tạo lười: liveness không phụ thuộc vào DB.
    # Mọi transaction mặc định chỉ đọc; timeout bảo vệ health check khi DB chậm.
    # Đây không thay thế quyền tối thiểu của một database role chỉ đọc.
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=2,
        max_overflow=0,
        pool_timeout=5,
        connect_args={
            "connect_timeout": 5,
            "options": (
                "-c default_transaction_read_only=on "
                "-c statement_timeout=3000 -c lock_timeout=2000"
            ),
        },
        hide_parameters=True,
        echo=False,
    )


@lru_cache
def get_etl_engine() -> Engine:
    settings = get_settings()
    if not settings.etl_db_user.strip():
        raise DatabaseNotConfigured()
    if settings.etl_db_user.strip().lower() == "postgres":
        raise EtlDatabaseConfigurationError()
    if settings.etl_db_name != EXPECTED_DATABASE_NAME:
        raise EtlDatabaseConfigurationError()

    url = URL.create(
        drivername="postgresql+psycopg",
        username=settings.etl_db_user,
        password=settings.etl_db_password.get_secret_value(),
        host=settings.etl_db_host,
        port=settings.etl_db_port,
        database=settings.etl_db_name,
    )
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=2,
        max_overflow=0,
        pool_timeout=5,
        connect_args={
            "connect_timeout": 5,
            "options": (
                "-c default_transaction_read_only=off "
                "-c statement_timeout=300000 -c lock_timeout=5000"
            ),
        },
        hide_parameters=True,
        echo=False,
    )

def _safe_cleanup_session(db: Session | None) -> None:
    """Đảm bảo rollback và đóng session an toàn, không che khuất ngoại lệ gốc."""
    if db is None:
        return
    try:
        db.rollback()
    except Exception:
        logger.warning("db_session_rollback_failed")
    try:
        db.close()
    except Exception:
        logger.warning("db_session_close_failed")


def get_db() -> Generator[Session, None, None]:
    """
    Cung cấp phiên làm việc SQLAlchemy chỉ đọc cho các endpoint nghiệp vụ.
    - Bắt lỗi cấu hình, thiếu driver, sai database và lỗi kết nối trước yield -> HTTP 503 an toàn.
    - Không bắt SQLAlchemyError phát sinh sau yield để ngoại lệ truy vấn đi đúng tầng xử lý.
    - Luôn rollback và đóng session an toàn ở khối finally.
    """
    try:
        engine = get_engine()
    except DatabaseNotConfigured as exc:
        logger.warning("db_not_configured")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DB_NOT_CONFIGURED",
                "message": "Cơ sở dữ liệu chưa được cấu hình đầy đủ.",
            },
        ) from exc
    except ImportError as exc:
        logger.warning("db_driver_unavailable")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DB_DRIVER_UNAVAILABLE",
                "message": "Thiếu thư viện driver kết nối PostgreSQL.",
            },
        ) from exc
    except SQLAlchemyError as exc:
        logger.warning("db_engine_unavailable")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DB_UNAVAILABLE",
                "message": "Không thể kết nối tới cơ sở dữ liệu.",
            },
        ) from exc

    session_factory = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    db: Session | None = None
    try:
        db = session_factory()
        # Bắt buộc thiết lập giao dịch chỉ đọc trước mọi truy vấn kiểm tra
        db.execute(text("SET TRANSACTION READ ONLY"))
        current_db = db.execute(text("SELECT current_database()")).scalar_one_or_none()
    except SQLAlchemyError as exc:
        _safe_cleanup_session(db)
        logger.warning("db_session_init_failed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "DB_UNAVAILABLE",
                "message": "Không thể khởi tạo phiên làm việc cơ sở dữ liệu.",
            },
        ) from exc

    if current_db != EXPECTED_DATABASE_NAME:
        _safe_cleanup_session(db)
        logger.warning("db_wrong_database")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "WRONG_DATABASE",
                "message": "Cơ sở dữ liệu kết nối không đúng hệ thống mục tiêu.",
            },
        )

    try:
        yield db
    finally:
        _safe_cleanup_session(db)