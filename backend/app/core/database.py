from functools import lru_cache

from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine

from app.core.config import get_settings


class DatabaseNotConfigured(Exception):
    """Chưa thiết lập tài khoản kết nối trên máy phát triển."""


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
