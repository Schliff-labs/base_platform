from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

SEGMENT_LABELS = ("reach", "grasp", "move", "place", "release")


def now() -> datetime:
    return datetime.now(UTC)


class Dataset(SQLModel, table=True):
    """One immutable version of a dataset. v1 is raw; every export adds a version."""

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    version: int = 1
    kind: str = "raw"  # raw | curated
    parent_id: int | None = Field(default=None, foreign_key="dataset.id")
    source: str = "teleop"  # teleop | egocentric
    task: str = ""
    root: str = ""
    fps: float = 0
    robot_type: str | None = None
    created_at: datetime = Field(default_factory=now)


class Episode(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    dataset_id: int = Field(foreign_key="dataset.id", index=True)
    index: int
    source: str
    uri: str
    fps: float
    n_frames: int
    duration_s: float
    task: str = ""
    consent: bool = False
    checksum: str = ""
    status: str = "new"  # new | kept | rejected
    parent_episode_id: int | None = None


class Segment(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    episode_id: int = Field(foreign_key="episode.id", index=True)
    t_start: float
    t_end: float
    label: str
    text: str = ""
    origin: str = "auto"  # auto | manual


class QAResult(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    episode_id: int = Field(foreign_key="episode.id", index=True)
    module: str
    score: float
    flags: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    details: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))


class TrainRun(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    dataset_id: int = Field(foreign_key="dataset.id", index=True)
    policy: str = "act"
    steps: int
    batch_size: int = 8
    seed: int = 1000
    log_freq: int = 50
    device: str = "mps"
    status: str = "running"  # running | done | failed | stopped | interrupted
    output_dir: str = ""
    error: str = ""
    created_at: datetime = Field(default_factory=now)
    finished_at: datetime | None = None


class EvalRun(SQLModel, table=True):
    """Robot trials for one dataset version. Always typed in by a person."""

    id: int | None = Field(default=None, primary_key=True)
    dataset_id: int = Field(foreign_key="dataset.id", index=True)
    train_run_id: int | None = Field(default=None, foreign_key="trainrun.id")
    policy: str = "act"
    train_steps: int
    trials: int
    successes: int
    notes: str = ""
    date: datetime = Field(default_factory=now)


class Job(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    kind: str
    dataset_id: int | None = None
    status: str = "queued"  # queued | running | done | failed
    progress: int = 0
    total: int = 0
    message: str = ""
    error: str = ""
    result: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=now)
    finished_at: datetime | None = None


class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    salt: str
    password_hash: str
    created_at: datetime = Field(default_factory=now)


class UserSession(SQLModel, table=True):
    token_hash: str = Field(primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    expires_at: datetime


class SampleRequest(SQLModel, table=True):
    """Sent from the landing page by someone who wants data."""

    id: int | None = Field(default=None, primary_key=True)
    name: str
    email: str
    lab: str = ""
    message: str
    created_at: datetime = Field(default_factory=now)
