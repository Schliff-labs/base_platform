import os
import sqlite3
from datetime import datetime
from functools import lru_cache

from sqlalchemy import event
from sqlalchemy.dialects.sqlite import dialect as sqlite_dialect
from sqlmodel import Session, SQLModel, create_engine

from datalab import config
from datalab.core import models  # noqa: F401  (registers the tables)


def _add_missing_columns(path) -> None:
    """Brings an older database up to date. Only ever adds columns, and backs up the file first."""
    conn = sqlite3.connect(path, timeout=30)
    try:
        todo = []
        for table in SQLModel.metadata.sorted_tables:
            have = {row[1] for row in conn.execute(f'PRAGMA table_info("{table.name}")')}
            for col in table.columns if have else ():
                if col.name not in have:
                    default = col.default.arg if col.default is not None and col.default.is_scalar else None
                    if default is None and not col.nullable:
                        raise RuntimeError(f"Can't add {table.name}.{col.name}: it needs a default")
                    literal = "NULL" if default is None else repr(int(default) if type(default) is bool else default)
                    kind = col.type.compile(dialect=sqlite_dialect())
                    todo.append(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {kind} DEFAULT {literal}')
        if not todo:
            return
        copy = sqlite3.connect(path.with_name(f"datalab.backup-{datetime.now():%Y%m%d-%H%M%S}.db"))
        conn.backup(copy)
        copy.close()
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            for statement in todo:
                conn.execute(statement)
    finally:
        conn.close()


@lru_cache
def engine():
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    _add_missing_columns(config.DATA_DIR / "datalab.db")
    eng = create_engine(
        f"sqlite:///{config.DATA_DIR / 'datalab.db'}", connect_args={"check_same_thread": False, "timeout": 30}
    )

    @event.listens_for(eng, "connect")
    def _pragmas(conn, _):
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")

    SQLModel.metadata.create_all(eng)
    return eng


def session() -> Session:
    return Session(engine(), expire_on_commit=False)


@lru_cache
def _site_engine(url: str):
    _, _, rest = url.partition("://")
    return create_engine(f"postgresql+psycopg://{rest}", pool_pre_ping=True, connect_args={"connect_timeout": 5})


def site_url() -> str | None:
    return os.environ.get("SITE_DATABASE_URL")


def requests_session() -> Session:
    """Requests live in the public site's database once it is online, otherwise in the local one."""
    url = site_url()
    return Session(_site_engine(url), expire_on_commit=False) if url else session()
