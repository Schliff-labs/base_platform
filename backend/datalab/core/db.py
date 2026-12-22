from functools import lru_cache

from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine

from datalab import config
from datalab.core import models  # noqa: F401  (registers the tables)


@lru_cache
def engine():
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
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
