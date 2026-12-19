from collections.abc import Generator

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from alembic import command
from alembic.config import Config

from app.config.settings import BACKEND_DIR, settings


class Base(DeclarativeBase):
    pass


connect_args = {}
if settings.database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    future=True,
)

if settings.database_url.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app import models  # noqa: F401

    if settings.env == "test":
        Base.metadata.create_all(bind=engine)
        return

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    tables = set(inspect(engine).get_table_names())
    model_tables = set(Base.metadata.tables)
    existing_model_tables = tables & model_tables
    if existing_model_tables and "alembic_version" not in tables:
        missing = model_tables - tables
        if missing:
            raise RuntimeError(
                "Found an unversioned, incomplete SIGNAL database. Back it up and "
                f"review missing tables before migrating: {', '.join(sorted(missing))}"
            )
        # Databases from the earlier create_all startup already match the current
        # metadata; stamp them so Alembic can manage subsequent schema changes.
        command.stamp(config, "head")
    command.upgrade(config, "head")
