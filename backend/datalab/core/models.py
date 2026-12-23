from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

SEGMENT_LABELS = ("reach", "grasp", "move", "place", "release")


def now() -> datetime:
    return datetime.now(UTC)


class Contributor(SQLModel, table=True):
    """Someone who records. Use a code, not a name: it is written into exported datasets."""

    id: int | None = Field(default=None, primary_key=True)
    code: str = Field(unique=True, index=True)
    consent_version: str = ""  # which consent text they signed; the signed form itself is kept elsewhere
    consent_date: date | None = None
    hourly_rate_eur: float | None = None
    revenue_share_pct: float | None = None
    created_at: datetime = Field(default_factory=now)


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
    # How it was recorded. Every version of a dataset shares what is entered on v1.
    contributor_id: int | None = Field(default=None, foreign_key="contributor.id")
    protocol_version: str = ""
    hardware: str = ""
    cost_eur: float | None = None  # everything spent to get this recording
    in_metrics: bool = True  # off for demos and other people's data
    # Whose data this is, and what they agreed we may keep using. Empty customer: our own.
    customer: str = ""  # a code, not a name
    reuse: str = "none"  # none | results (anonymised findings) | data
    converted_from: str = ""  # the format it arrived in, if it had to be converted
    # Curated versions: what was taken out, and by which checks. {episodes, of, flags, unflagged, checks}
    removed: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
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
    decided_by: str = ""  # auto | person; empty if undecided or not recorded
    parent_episode_id: int | None = None
    operator: str = ""  # who controlled the robot, as a code
    session: str = ""  # recorded in one sitting


class Segment(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    episode_id: int = Field(foreign_key="episode.id", index=True)
    t_start: float
    t_end: float
    label: str
    text: str = ""
    origin: str = "auto"  # auto | manual
    code_version: str = ""  # of the module that drafted it, see registry.fingerprint


class LabelCheck(SQLModel, table=True):
    """A person's verdict on one automatic label. Copies the label, so it survives later edits."""

    id: int | None = Field(default=None, primary_key=True)
    episode_id: int = Field(foreign_key="episode.id", index=True)
    label: str
    t_start: float
    t_end: float
    correct: bool
    created_at: datetime = Field(default_factory=now)


class QAResult(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    episode_id: int = Field(foreign_key="episode.id", index=True)
    module: str
    score: float
    flags: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    details: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    # What produced this result, so results from different months can be compared. See registry.fingerprint.
    code_version: str = ""
    settings: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    checked_at: datetime | None = Field(default_factory=now, nullable=True)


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


FAILURES = ("missed_grasp", "dropped", "missed_target", "other")


class Trial(SQLModel, table=True):
    """One attempt by the robot, in the order it was run."""

    id: int | None = Field(default=None, primary_key=True)
    eval_run_id: int = Field(foreign_key="evalrun.id", index=True)
    number: int
    start: str = ""  # which marked start position
    success: bool
    failure: str = ""  # one of FAILURES, empty on success
    notes: str = ""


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
