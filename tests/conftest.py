import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

os.environ["JWT_SECRET_KEY"] = "pytest-jwt-secret-key-min-32-characters-long-"
os.environ["REDIS_URL"] = os.getenv("TEST_REDIS_URL", "redis://127.0.0.1:6379/15")
os.environ["UPLOAD_DIR"] = os.path.join(tempfile.gettempdir(), "taskflow_test_uploads")


def _mysql_available() -> bool:
    try:
        import pymysql

        conn = pymysql.connect(
            host="127.0.0.1",
            port=3306,
            user="root",
            password="rootpassword",
            database="taskflow_test",
            connect_timeout=2,
        )
        conn.close()
        return True
    except Exception:
        return False


def _resolve_database_url() -> str:
    if os.getenv("TEST_DATABASE_URL"):
        return os.environ["TEST_DATABASE_URL"]
    if _mysql_available():
        return "mysql+pymysql://root:rootpassword@127.0.0.1:3306/taskflow_test?charset=utf8mb4"
    db_path = os.path.join(tempfile.gettempdir(), "taskflow_pytest.db")
    if os.path.exists(db_path):
        os.remove(db_path)
    return f"sqlite+pysqlite:///{db_path}"


os.environ["DATABASE_URL"] = _resolve_database_url()

from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.core import database as db_module  # noqa: E402
from app.core.database import Base  # noqa: E402

if os.environ["DATABASE_URL"].startswith("sqlite"):
    engine = create_engine(
        os.environ["DATABASE_URL"],
        connect_args={"check_same_thread": False},
    )
else:
    engine = create_engine(
        os.environ["DATABASE_URL"],
        pool_pre_ping=True,
        pool_recycle=3600,
    )

db_module.engine = engine
db_module.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def prepare_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(autouse=True)
def clean_tables(prepare_database):
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(text(f"DELETE FROM {table.name}"))
    try:
        from app.core.redis_client import get_redis

        get_redis().flushdb()
    except Exception:
        pass
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def register(client: TestClient, email: str, password: str = "password123"):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": "Test User"},
    )
    assert r.status_code == 201, r.text
    return r.json()


def auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}
