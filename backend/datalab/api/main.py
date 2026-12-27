"""HTTP API. Open on localhost until an account exists; after that it needs a sign-in."""

import itertools
import logging
import shutil
import time
import uuid
from contextlib import asynccontextmanager, contextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import delete, text
from sqlalchemy.exc import DBAPIError
from sqlmodel import Session, select
from starlette.middleware.trustedhost import TrustedHostMiddleware

from datalab import auth, bench, config, evals, jobs, metrics, pipeline, training
from datalab.core.context import Context
from datalab.core.db import requests_session, session, site_url
from datalab.core.lerobot_io import DatasetError
from datalab.core.models import (
    FAILURES,
    SEGMENT_LABELS,
    Contributor,
    Dataset,
    Episode,
    EvalRun,
    Job,
    LabelCheck,
    QAResult,
    SampleRequest,
    Segment,
    TrainRun,
    Trial,
)
from datalab.core.registry import modules
from datalab.core.video import VideoError, browser_preview
from datalab.push import store

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    logging.basicConfig(level=logging.INFO)
    jobs.recover()
    training.recover()
    yield
    training.shutdown()


app = FastAPI(title="Schliff Labs data platform", lifespan=lifespan)
# Stops other websites from reaching the API through a hostname they control.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


# Reachable without signing in: the sign-in itself and the landing page's form.
PUBLIC = {("GET", "/api/auth"), ("POST", "/api/auth"), ("DELETE", "/api/auth"), ("POST", "/api/requests")}


@app.middleware("http")
async def _require_sign_in(request: Request, call_next):
    if (request.method, request.url.path) not in PUBLIC:
        with session() as db:
            if auth.enabled(db) and not auth.current_user(db, request.cookies.get(auth.COOKIE)):
                return JSONResponse({"detail": "Please sign in"}, 401)
    return await call_next(request)


@app.exception_handler(DatasetError)
async def _dataset_error(_: Request, exc: DatasetError):
    return JSONResponse({"detail": str(exc)}, 400)


def _get(db: Session, model, id_: int):
    row = db.get(model, id_)
    if row is None:
        raise HTTPException(404, f"{model.__name__} {id_} not found")
    return row


def _editable(db: Session, episode: Episode) -> None:
    if _get(db, Dataset, episode.dataset_id).kind != "raw":
        raise HTTPException(409, "Curated versions are frozen. Edit the raw version and export again.")


# ---------- sign-in ----------


class Credentials(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


@app.get("/api/auth")
def auth_state(request: Request):
    with session() as db:
        user = auth.current_user(db, request.cookies.get(auth.COOKIE))
        return {"enabled": auth.enabled(db), "email": user.email if user else None}


@app.post("/api/auth")
def sign_in(body: Credentials, request: Request, response: Response):
    with session() as db:
        if not auth.enabled(db):
            raise HTTPException(400, "No accounts exist yet")
        try:
            token = auth.sign_in(db, body.email, body.password)
        except auth.AuthError as exc:
            raise HTTPException(401, str(exc)) from exc
    https = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
    response.set_cookie(
        auth.COOKIE, token, max_age=int(auth.LIFETIME.total_seconds()), httponly=True, samesite="lax", secure=https
    )
    return {"ok": True}


@app.delete("/api/auth", status_code=204)
def sign_out(request: Request, response: Response) -> None:
    with session() as db:
        auth.sign_out(db, request.cookies.get(auth.COOKIE))
    response.delete_cookie(auth.COOKIE)


# ---------- requests from the landing page ----------

MAX_REQUESTS_PER_HOUR = 30
_request_times: list[float] = []


class SampleRequestIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    lab: str = Field(default="", max_length=200)
    message: str = Field(min_length=1, max_length=4000)


@app.post("/api/requests", status_code=201)
def add_request(body: SampleRequestIn):
    # Anyone can call this, so cap how fast it can fill the database.
    _request_times[:] = [t for t in _request_times if time.monotonic() - t < 3600]
    if len(_request_times) >= MAX_REQUESTS_PER_HOUR:
        raise HTTPException(429, "Too many requests right now. Please try again later.")
    _request_times.append(time.monotonic())
    with session() as db:
        db.add(SampleRequest(**body.model_dump()))
        db.commit()
    return {"ok": True}


@contextmanager
def _requests_db():
    try:
        with requests_session() as db:
            if site_url():
                SampleRequest.__table__.create(db.connection(), checkfirst=True)
            yield db
    except DBAPIError as exc:
        if not site_url():
            raise
        log.warning("Site database: %s", exc.orig)
        raise HTTPException(502, "Can't read the public site's database. Check SITE_DATABASE_URL.") from exc


@app.get("/api/requests")
def list_requests() -> list[SampleRequest]:
    with _requests_db() as db:
        if site_url():  # the site's privacy policy promises this
            db.exec(text("DELETE FROM samplerequest WHERE created_at < now() - interval '12 months'"))
            db.commit()
        return db.exec(select(SampleRequest).order_by(SampleRequest.id.desc())).all()


@app.delete("/api/requests/{request_id}", status_code=204)
def delete_request(request_id: int) -> None:
    with _requests_db() as db:
        db.delete(_get(db, SampleRequest, request_id))
        db.commit()


# ---------- datasets ----------


def _module_state(db: Session, d: Dataset, rows: list[dict]) -> list[dict]:
    """The dataset's pipeline steps, and whether each has covered every episode."""
    in_dataset = select(Episode.id).where(Episode.dataset_id == d.id)
    covered: dict[str, int] = {}
    for name in db.exec(select(QAResult.module).where(QAResult.episode_id.in_(in_dataset))):
        covered[name] = covered.get(name, 0) + 1
    order = ["ingest_meta", "qa_video", "qa_motion", "qa_hands"]
    steps = [m for m in modules().values() if d.source in m.sources]
    steps.sort(key=lambda m: (m.stage != "qa", order.index(m.name) if m.name in order else len(order)))
    return [
        {
            "name": m.name,
            "title": m.title,
            "stage": m.stage,
            "done": covered.get(m.name, 0) == len(rows) if m.stage == "qa" else any(r["segments"] for r in rows),
        }
        for m in steps
    ]


def _episode_rows(db: Session, dataset_id: int) -> list[dict]:
    episodes = db.exec(select(Episode).where(Episode.dataset_id == dataset_id).order_by(Episode.index)).all()
    in_dataset = select(Episode.id).where(Episode.dataset_id == dataset_id)
    qa: dict[int, list[QAResult]] = {}
    for r in db.exec(select(QAResult).where(QAResult.episode_id.in_(in_dataset))):
        qa.setdefault(r.episode_id, []).append(r)
    segments: dict[int, list[Segment]] = {}
    for s in db.exec(select(Segment).where(Segment.episode_id.in_(in_dataset)).order_by(Segment.t_start)):
        segments.setdefault(s.episode_id, []).append(s)
    return [
        e.model_dump()
        | {
            "score": min((r.score for r in qa[e.id]), default=None) if e.id in qa else None,
            "flags": sorted({f for r in qa.get(e.id, []) for f in r.flags}),
            "flag_text": {k: v for r in qa.get(e.id, []) for k, v in r.details.get("flag_text", {}).items()},
            "segments": segments.get(e.id, []),
        }
        for e in episodes
    ]


def _summary(db: Session, d: Dataset) -> dict:
    rows = _episode_rows(db, d.id)
    flags: dict[str, int] = {}
    for r in rows:
        for f in r["flags"]:
            flags[f] = flags.get(f, 0) + 1
    return d.model_dump() | {
        "episodes": len(rows),
        "duration_s": sum(r["duration_s"] for r in rows),
        "kept_s": sum(r["duration_s"] for r in rows if r["status"] == "kept"),
        "frames": sum(r["n_frames"] for r in rows),
        "status": {s: sum(r["status"] == s for r in rows) for s in ("new", "kept", "rejected")},
        "checked": sum(r["score"] is not None for r in rows),
        "flagged": sum(bool(r["flags"]) for r in rows),
        "labelled": sum(bool(r["segments"]) for r in rows),
        "flags": flags,
        "pushes": (store.folder(d) / "pushes.json").exists(),
    }


@app.get("/api/datasets")
def list_datasets():
    with session() as db:
        return [_summary(db, d) for d in db.exec(select(Dataset).order_by(Dataset.name, Dataset.version))]


@app.get("/api/datasets/{dataset_id}")
def get_dataset(dataset_id: int):
    with session() as db:
        d = _get(db, Dataset, dataset_id)
        family = db.exec(select(Dataset).where(Dataset.name == d.name).order_by(Dataset.version)).all()
        parent = db.get(Dataset, d.parent_id) if d.parent_id else None
        rows = _episode_rows(db, d.id)
        return _summary(db, d) | {
            "parent": parent and _summary(db, parent),
            "cameras": Context(d, []).cameras(Episode(source=d.source)),
            "modules": _module_state(db, d, rows),
            "versions": [{"id": v.id, "version": v.version, "kind": v.kind} for v in family],
            "train_runs": len(db.exec(select(TrainRun.id).where(TrainRun.dataset_id == d.id)).all()),
            "evals": len(db.exec(select(EvalRun.id).where(EvalRun.dataset_id == d.id)).all()),
        }


@app.get("/api/datasets/{dataset_id}/episodes")
def list_episodes(dataset_id: int):
    with session() as db:
        _get(db, Dataset, dataset_id)
        return _episode_rows(db, dataset_id)


CODE = r"^[A-Za-z0-9_-]{0,40}$"  # codes, not names: they are stored with the data


class DatasetPatch(BaseModel):
    contributor_id: int | None = None
    protocol_version: str | None = Field(default=None, max_length=40)
    hardware: str | None = Field(default=None, max_length=300)
    cost_eur: float | None = Field(default=None, ge=0)
    in_metrics: bool | None = None
    customer: str | None = Field(default=None, pattern=CODE)
    reuse: Literal["none", "results", "data"] | None = None


@app.patch("/api/datasets/{dataset_id}")
def patch_dataset(dataset_id: int, body: DatasetPatch) -> Dataset:
    with session() as db:
        d = _get(db, Dataset, dataset_id)
        if d.kind != "raw":
            raise HTTPException(409, "Edit the raw version: every version shares its recording details")
        values = body.model_dump(exclude_unset=True)
        if values.get("contributor_id"):
            _get(db, Contributor, values["contributor_id"])
        for key, value in values.items():
            if value is None and key not in ("contributor_id", "cost_eur"):
                continue
            setattr(d, key, value)
        db.add(d)
        db.commit()
        return d


class Recorded(BaseModel):
    """Who controlled the robot, and in which sitting, for a range of episodes."""

    first: int = Field(ge=0)
    last: int = Field(ge=0)
    operator: str = Field(default="", pattern=CODE)
    session: str = Field(default="", pattern=CODE)


@app.post("/api/datasets/{dataset_id}/recorded")
def set_recorded(dataset_id: int, body: Recorded):
    with session() as db:
        if _get(db, Dataset, dataset_id).kind != "raw":
            raise HTTPException(409, "Edit the raw version. Curated versions are frozen")
        rows = db.exec(
            select(Episode).where(Episode.dataset_id == dataset_id, Episode.index >= body.first, Episode.index <= body.last)
        ).all()
        if not rows:
            raise HTTPException(422, "No episode has a number in that range")
        for e in rows:
            e.operator, e.session = body.operator, body.session
            db.add(e)
        db.commit()
        return {"episodes": len(rows)}


# ---------- contributors ----------


class ContributorIn(BaseModel):
    code: str = Field(pattern=r"^[A-Za-z0-9_-]{1,40}$")
    consent_version: str = Field(default="", max_length=40)
    consent_date: date | None = None
    hourly_rate_eur: float | None = Field(default=None, ge=0)
    revenue_share_pct: float | None = Field(default=None, ge=0, le=100)


@app.get("/api/contributors")
def list_contributors():
    with session() as db:
        return [c.model_dump() | metrics.contributor(db, c) for c in db.exec(select(Contributor).order_by(Contributor.code))]


@app.post("/api/contributors", status_code=201)
def add_contributor(body: ContributorIn) -> Contributor:
    with session() as db:
        if db.exec(select(Contributor).where(Contributor.code == body.code)).first():
            raise HTTPException(409, f"{body.code} already exists")
        row = Contributor(**body.model_dump())
        db.add(row)
        db.commit()
        return row


@app.delete("/api/contributors/{contributor_id}", status_code=204)
def delete_contributor(contributor_id: int) -> None:
    with session() as db:
        row = _get(db, Contributor, contributor_id)
        used = db.exec(select(Dataset.name).where(Dataset.contributor_id == contributor_id)).first()
        if used:
            raise HTTPException(409, f"{row.code} recorded {used}, so the entry has to stay")
        db.delete(row)
        db.commit()


# ---------- metrics and label checks ----------


@app.get("/api/metrics")
def get_metrics():
    with session() as db:
        return metrics.overview(db)


@app.get("/api/label-checks/next")
def next_label(dataset_id: int):
    """A random automatic label nobody has judged yet."""
    with session() as db:
        d = _get(db, Dataset, dataset_id)
        row = metrics.random_unchecked(db, dataset_id)
        out = {"accuracy": metrics.label_accuracy(db, [dataset_id]), "segment": None}
        if row:
            segment, episode = row
            out |= {"segment": segment, "episode": episode, "cameras": Context(d, [episode]).cameras(episode)}
        return out


class LabelVerdict(BaseModel):
    segment_id: int
    correct: bool


@app.post("/api/label-checks", status_code=201)
def check_label(body: LabelVerdict) -> LabelCheck:
    with session() as db:
        s = _get(db, Segment, body.segment_id)
        _editable(db, _get(db, Episode, s.episode_id))
        if s.origin != "auto":
            raise HTTPException(409, "A person already edited this label")
        row = LabelCheck(episode_id=s.episode_id, label=s.label, t_start=s.t_start, t_end=s.t_end, correct=body.correct)
        db.add(row)
        db.commit()
        return row


class ImportLeRobot(BaseModel):
    path: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=80)
    task: str = ""
    consent: bool = False


@app.post("/api/datasets/import", status_code=202)
def import_lerobot(body: ImportLeRobot) -> Job:
    return jobs.submit(
        "ingest", None, lambda p: pipeline.ingest_lerobot(body.path, body.name, body.consent, body.task, p)
    )


@app.post("/api/datasets/upload", status_code=201)
def upload_videos(
    files: Annotated[list[UploadFile], File()],
    name: Annotated[str, Form(min_length=1, max_length=80)],
    task: Annotated[str, Form()] = "",
    consent: Annotated[bool, Form()] = False,
):
    tmp = config.subdir("uploads") / uuid.uuid4().hex
    tmp.mkdir()
    try:
        saved = []
        for i, f in enumerate(files):
            path = tmp / str(i)
            with path.open("wb") as out:
                shutil.copyfileobj(f.file, out)
            saved.append((Path(f.filename or "video.mp4").name, path))
        return pipeline.ingest_videos(saved, name, consent, task)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class RunModules(BaseModel):
    stage: Literal["qa", "segment", "all"] = "all"
    module: str | None = None  # just this one


@app.post("/api/datasets/{dataset_id}/run", status_code=202)
def run_modules(dataset_id: int, body: RunModules) -> Job:
    with session() as db:
        _get(db, Dataset, dataset_id)
    if body.module and body.module not in modules():
        raise HTTPException(404, f"No module {body.module}")
    stage = None if body.stage == "all" else body.stage
    names = [body.module] if body.module else None
    return jobs.submit("run", dataset_id, lambda p: pipeline.run_modules(dataset_id, stage, names, p))


@app.post("/api/datasets/{dataset_id}/apply-suggestions")
def apply_suggestions(dataset_id: int):
    with session() as db:
        if _get(db, Dataset, dataset_id).kind != "raw":
            raise HTTPException(409, "Curated versions are frozen")
    return pipeline.apply_suggestions(dataset_id)


class ExportIn(BaseModel):
    no_faces: bool = False  # first-person video: a person confirms no kept video shows a recognisable face


@app.post("/api/datasets/{dataset_id}/export", status_code=202)
def export(dataset_id: int, body: ExportIn | None = None) -> Job:
    with session() as db:
        _get(db, Dataset, dataset_id)
    no_faces = bool(body and body.no_faces)
    return jobs.submit("export", dataset_id, lambda p: pipeline.export(dataset_id, p, no_faces))


# ---------- pushes ----------


@app.post("/api/datasets/{dataset_id}/pushes", status_code=202)
def track_pushes(dataset_id: int) -> Job:
    with session() as db:
        d = _get(db, Dataset, dataset_id)
    if d.source != "egocentric" or d.kind != "raw":
        raise HTTPException(409, "Only uploaded videos can be tracked, in their raw version")
    return jobs.submit("pushes", dataset_id, lambda p: store.track(dataset_id, p))


@app.get("/api/datasets/{dataset_id}/pushes")
def get_pushes(dataset_id: int) -> dict | None:
    with session() as db:
        return store.load(_get(db, Dataset, dataset_id))


@app.get("/api/datasets/{dataset_id}/pushes/{index}/video")
def push_video(dataset_id: int, index: int):
    with session() as db:
        path = store.folder(_get(db, Dataset, dataset_id)) / f"checked_{index}.mp4"
    if not path.exists():
        raise HTTPException(404, f"Video {index} was not tracked")
    return FileResponse(path, media_type="video/mp4")


@app.get("/api/modules")
def list_modules():
    return [
        {"name": m.name, "title": m.title, "stage": m.stage, "sources": m.sources, "description": m.description}
        for m in modules().values()
    ]


# ---------- episodes ----------


@app.get("/api/episodes")
def all_episodes(status: Literal["new", "kept", "rejected"] | None = None, dataset_id: int | None = None):
    """Raw recordings across datasets. Curated versions hold copies, so they are left out."""
    with session() as db:
        query = select(Dataset).where(Dataset.kind == "raw").order_by(Dataset.name)
        if dataset_id:
            query = query.where(Dataset.id == dataset_id)
        return [
            r | {"dataset": {"id": d.id, "name": d.name, "version": d.version, "kind": d.kind}}
            for d in db.exec(query)
            for r in _episode_rows(db, d.id)
            if status is None or r["status"] == status
        ]


@app.get("/api/bench")
def test_bench():
    return bench.status()


def _downsample(sig, points: int = 300) -> dict:
    pick = np.unique(np.linspace(0, len(sig.t) - 1, min(points, len(sig.t))).astype(int))

    def series(array):
        return None if array is None else np.nan_to_num(array[pick]).round(3).T.tolist()

    t = (sig.t - sig.t[0])[pick].round(3).tolist()
    return {"t": t, "names": sig.names, "state": series(sig.state), "action": series(sig.action)}


@app.get("/api/episodes/{episode_id}")
def get_episode(episode_id: int):
    with session() as db:
        e = _get(db, Episode, episode_id)
        d = _get(db, Dataset, e.dataset_id)
        ctx = Context(d, [e])
        sig = ctx.signals(e)
        order = list(db.exec(select(Episode.id).where(Episode.dataset_id == d.id).order_by(Episode.index)))
        at = order.index(e.id)
        return e.model_dump() | {
            "dataset": d,
            "cameras": ctx.cameras(e),
            "segments": db.exec(select(Segment).where(Segment.episode_id == e.id).order_by(Segment.t_start)).all(),
            "qa": db.exec(select(QAResult).where(QAResult.episode_id == e.id).order_by(QAResult.module)).all(),
            "signals": _downsample(sig) if sig else None,
            "prev_id": order[at - 1] if at else None,
            "next_id": order[at + 1] if at + 1 < len(order) else None,
        }


class EpisodePatch(BaseModel):
    status: Literal["new", "kept", "rejected"] | None = None
    task: str | None = None
    consent: bool | None = None


@app.patch("/api/episodes/{episode_id}")
def patch_episode(episode_id: int, body: EpisodePatch) -> Episode:
    with session() as db:
        e = _get(db, Episode, episode_id)
        _editable(db, e)
        for key, value in body.model_dump(exclude_none=True).items():
            setattr(e, key, value)
        if body.status:
            e.decided_by = "" if body.status == "new" else "person"
        db.add(e)
        db.commit()
        return e


class SegmentIn(BaseModel):
    t_start: float = Field(ge=0)
    t_end: float
    label: Literal[SEGMENT_LABELS]
    text: str = ""

    @model_validator(mode="after")
    def _ordered(self):
        if self.t_end <= self.t_start:
            raise ValueError("a segment must end after it starts")
        return self


@app.put("/api/episodes/{episode_id}/segments")
def put_segments(episode_id: int, body: list[SegmentIn]) -> list[Segment]:
    with session() as db:
        e = _get(db, Episode, episode_id)
        _editable(db, e)
        body = sorted(body, key=lambda s: s.t_start)
        if body and body[-1].t_end > e.duration_s + 0.05:
            raise HTTPException(422, "A segment ends after the episode does")
        if any(a.t_end > b.t_start + 1e-3 for a, b in itertools.pairwise(body)):
            raise HTTPException(422, "Segments overlap")
        db.exec(delete(Segment).where(Segment.episode_id == e.id))
        rows = [Segment(episode_id=e.id, origin="manual", **s.model_dump()) for s in body]
        db.add_all(rows)
        db.commit()
        return rows


@app.get("/api/episodes/{episode_id}/video/{camera}")
def episode_video(episode_id: int, camera: str):
    with session() as db:
        e = _get(db, Episode, episode_id)
        ctx = Context(_get(db, Dataset, e.dataset_id), [e])
    if camera not in ctx.cameras(e):
        raise HTTPException(404, f"No camera {camera}")
    try:
        path = browser_preview(ctx.clip(e, camera), config.subdir("previews") / f"{e.checksum[:32]}_{camera}.mp4")
    except VideoError as exc:
        raise HTTPException(500, f"Could not decode the video: {exc}") from exc
    return FileResponse(path, media_type="video/mp4")


# ---------- jobs ----------


@app.get("/api/jobs")
def list_jobs(limit: int = 20) -> list[Job]:
    with session() as db:
        return db.exec(select(Job).order_by(Job.id.desc()).limit(min(limit, 100))).all()


@app.get("/api/jobs/{job_id}")
def get_job(job_id: int) -> Job:
    with session() as db:
        return _get(db, Job, job_id)


# ---------- training ----------


class TrainRequest(BaseModel):
    dataset_id: int
    steps: int = Field(ge=1, le=1_000_000)
    batch_size: int = Field(default=8, ge=1, le=256)
    seed: int = 1000
    device: Literal["mps", "cpu", "cuda"] = "mps"


def _run_view(db: Session, run: TrainRun) -> dict:
    d = db.get(Dataset, run.dataset_id)
    curve = training.loss_curve(run)
    return run.model_dump() | {
        "dataset": {"id": d.id, "name": d.name, "version": d.version, "kind": d.kind},
        "step": run.steps if run.status == "done" else (curve[-1]["step"] if curve else 0),
        "loss": curve[-1]["loss"] if curve else None,
    }


@app.get("/api/train-runs")
def list_train_runs():
    with session() as db:
        return [_run_view(db, r) for r in db.exec(select(TrainRun).order_by(TrainRun.id.desc()))]


@app.post("/api/train-runs", status_code=201)
def start_training(body: TrainRequest):
    with session() as db:
        _get(db, Dataset, body.dataset_id)
    run = training.start(**body.model_dump())
    with session() as db:
        return _run_view(db, run)


@app.get("/api/train-runs/{run_id}")
def get_train_run(run_id: int):
    with session() as db:
        run = _get(db, TrainRun, run_id)
        path = training.log_path(run.id)
        log = path.read_text(errors="replace").splitlines() if path.exists() else []
        return _run_view(db, run) | {
            "curve": training.loss_curve(run),
            "log": [line for line in log if line.strip() and not line.startswith("Training:")][-60:],
            "checkpoint": training.checkpoint(run),
            "virtual_test": training.virtual_test(run),
            "rollout_command": training.rollout_command(run, db.get(Dataset, run.dataset_id)),
        }


@app.post("/api/train-runs/{run_id}/stop", status_code=202)
def stop_training(run_id: int):
    training.stop(run_id)
    return {"ok": True}


# ---------- evals ----------


class TrialIn(BaseModel):
    start: str = Field(default="", max_length=40)
    success: bool
    failure: Literal["", *FAILURES] = ""
    notes: str = Field(default="", max_length=300)

    @model_validator(mode="after")
    def _consistent(self):
        if self.success and self.failure:
            raise ValueError("a successful trial can't have a failure type")
        return self


class EvalIn(BaseModel):
    dataset_id: int
    train_run_id: int | None = None
    policy: str = "act"
    train_steps: int = Field(ge=1)
    trials: int = Field(ge=1, le=10_000)
    successes: int = Field(ge=0)
    notes: str = ""
    each: list[TrialIn] = []  # one entry per trial, in the order they were run

    @model_validator(mode="after")
    def _possible(self):
        if self.successes > self.trials:
            raise ValueError("there can't be more successes than trials")
        if self.each and (len(self.each), sum(t.success for t in self.each)) != (self.trials, self.successes):
            raise ValueError("the totals don't match the list of trials")
        return self


@app.get("/api/evals")
def list_evals():
    with session() as db:
        rows = db.exec(select(EvalRun, Dataset).join(Dataset).order_by(EvalRun.id.desc())).all()
        each: dict[int, list[Trial]] = {}
        for t in db.exec(select(Trial).order_by(Trial.number)):
            each.setdefault(t.eval_run_id, []).append(t)
        return [
            e.model_dump()
            | {"dataset": {"name": d.name, "version": d.version, "kind": d.kind}, "each": each.get(e.id, [])}
            for e, d in rows
        ]


@app.post("/api/evals", status_code=201)
def add_eval(body: EvalIn) -> EvalRun:
    with session() as db:
        _get(db, Dataset, body.dataset_id)
        if body.train_run_id and _get(db, TrainRun, body.train_run_id).dataset_id != body.dataset_id:
            raise HTTPException(422, "That training run used a different dataset version")
        row = EvalRun(**body.model_dump(exclude={"each"}))
        db.add(row)
        db.flush()
        db.add_all(Trial(eval_run_id=row.id, number=i, **t.model_dump()) for i, t in enumerate(body.each, 1))
        db.commit()
        return row


@app.delete("/api/evals/{eval_id}", status_code=204)
def delete_eval(eval_id: int) -> None:
    with session() as db:
        row = _get(db, EvalRun, eval_id)
        db.exec(delete(Trial).where(Trial.eval_run_id == eval_id))
        db.delete(row)
        db.commit()


@app.get("/api/receipts")
def receipts():
    with session() as db:
        names = sorted(set(db.exec(select(Dataset.name).where(Dataset.source == "teleop"))))
    return [evals.receipt(n) for n in names]
