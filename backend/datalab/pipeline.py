"""ingest -> qa -> review -> segment -> export. Used by both the API and the CLI."""

import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from pathlib import Path

import pandas as pd
from sqlalchemy import delete
from sqlmodel import func, select

from datalab import config, video_export
from datalab.core.context import WORKERS, Context
from datalab.core.convert import format_version, v21_to_v30
from datalab.core.db import session
from datalab.core.lerobot_io import DatasetError, LeRobotFolder, file_sha256, open_folder
from datalab.core.models import Contributor, Dataset, Episode, LabelCheck, QAResult, Segment, now
from datalab.core.registry import fingerprint, modules
from datalab.core.video import VideoError, probe, strip_private


def _quiet(done, total, message):
    pass


def slug(name: str) -> str:
    out = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if not out:
        raise DatasetError("The name needs at least one letter or digit")
    return out


def copy_tree(src: Path, dst: Path) -> None:
    """On macOS (APFS) this is a clone: instant, and it takes no extra space."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "darwin":
        if subprocess.run(["cp", "-cRL", str(src), str(dst)], capture_output=True, check=False).returncode == 0:
            return
        shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst)


def _require_new_name(db, name: str) -> None:
    if db.exec(select(Dataset).where(Dataset.name == name)).first():
        raise DatasetError(f"A dataset named {name} already exists. Pick another name.")


# ---------- ingest ----------


def ingest_lerobot(path: str, name: str, consent: bool, task: str = "", progress=_quiet) -> dict:
    src, name = Path(path).expanduser().resolve(), slug(name)
    old = format_version(src) if format_version(src) == "v2.1" else ""
    if not old:
        _ = LeRobotFolder(src).episodes  # fail early on a wrong folder or format
    with session() as db:
        _require_new_name(db, name)
    root = config.subdir("raw") / f"{name}_v1"
    if root.exists():
        raise DatasetError(f"{root} already exists but is not registered. Move it away first.")
    progress(0, 1, f"Converting from {old}" if old else "Copying the recording")
    try:
        if old:
            v21_to_v30(src, root)
        else:
            copy_tree(src, root)
        return _register_lerobot(root, name, 1, "raw", None, consent, task, progress, converted_from=old)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise


def _register_lerobot(root, name, version, kind, parent_id, consent, task, progress, **extra) -> dict:
    folder = LeRobotFolder(root)
    if "observation.state" not in folder.info["features"]:
        raise DatasetError("The dataset has no observation.state, so motion can't be checked")
    rows = []
    for done, (index, meta) in enumerate(folder.episodes.iterrows()):
        progress(done, len(folder.episodes), "Reading episodes")
        n = int(meta["length"])
        tasks = list(meta["tasks"]) if "tasks" in meta else []
        rows.append(
            Episode(
                dataset_id=0, index=int(index), source="teleop", uri=f"{root}#episode={index}", fps=folder.fps,
                n_frames=n, duration_s=n / folder.fps, task=task or (tasks[0] if tasks else ""),
                consent=consent, checksum=folder.checksum(index),
            )
        )  # fmt: skip
    with session() as db:
        dataset = Dataset(
            name=name, version=version, kind=kind, parent_id=parent_id, source="teleop", root=str(root),
            task=task or rows[0].task, fps=folder.fps, robot_type=folder.info.get("robot_type"), **extra,
        )  # fmt: skip
        db.add(dataset)
        db.flush()
        for row in rows:
            row.dataset_id = dataset.id
            db.add(row)
        db.commit()
    return {"dataset_id": dataset.id, "episodes": len(rows)}


def ingest_videos(files: list[tuple[str, Path]], name: str, consent: bool, task: str = "") -> dict:
    """Registers egocentric videos without their sound and metadata.

    `files` are (original name, path of a temporary copy, which the caller deletes).
    """
    name = slug(name)
    infos, clean = [], []
    for i, (original, path) in enumerate(files):
        try:
            infos.append(probe(path))
        except VideoError as exc:
            raise DatasetError(f"{original} is not a readable video: {exc}") from exc
        try:
            named = path.rename(path.with_name(f"{i}{Path(original).suffix.lower()}"))
            clean.append(strip_private(named, path.parent))
        except VideoError as exc:
            raise DatasetError(f"{original} was not stored: removing its sound and location failed ({exc})") from exc
    with session() as db:
        _require_new_name(db, name)
        root = config.subdir("raw") / f"{name}_v1"
        root.mkdir()
        dataset = Dataset(name=name, source="egocentric", task=task, root=str(root), fps=round(infos[0]["fps"], 3))
        db.add(dataset)
        db.flush()
        for i, (path, info) in enumerate(zip(clean, infos, strict=True)):
            target = root / f"episode_{i:03d}{path.suffix}"
            shutil.move(path, target)
            db.add(
                Episode(
                    dataset_id=dataset.id, index=i, source="egocentric", uri=str(target), fps=info["fps"],
                    n_frames=round(info["duration"] * info["fps"]), duration_s=info["duration"], task=task,
                    consent=consent, checksum=file_sha256(target),
                )
            )  # fmt: skip
        db.commit()
    return {"dataset_id": dataset.id, "episodes": len(files)}


# ---------- modules ----------


def run_modules(dataset_id: int, stage: str | None = None, names: list[str] | None = None, progress=_quiet) -> dict:
    with session() as db:
        dataset = db.get(Dataset, dataset_id)
        episodes = list(db.exec(select(Episode).where(Episode.dataset_id == dataset_id).order_by(Episode.index)))
    if dataset.kind != "raw":
        raise DatasetError("Curated versions are frozen. Run modules on the raw version and export again.")
    chosen = [
        m
        for m in modules().values()
        if dataset.source in m.sources and (not stage or m.stage == stage) and (not names or m.name in names)
    ]
    if not chosen:
        raise DatasetError(f"No module handles {dataset.source} data for this step")
    ctx = Context(dataset, episodes)
    total, done, flagged = len(chosen) * len(episodes), 0, set()
    for module in chosen:
        progress(done, total, module.name)
        code, settings = fingerprint(module)
        with ThreadPoolExecutor(WORKERS) as pool:
            futures = {pool.submit(module.run, ep, ctx): ep for ep in episodes}
            results = []
            for future in as_completed(futures):
                results.append((futures[future], future.result()))
                done += 1
                if done % 5 == 0:
                    progress(done, total, module.name)
        with session() as db:
            for ep, result in results:
                if result.flags:
                    flagged.add(ep.id)
                if module.stage == "qa":
                    db.exec(delete(QAResult).where(QAResult.episode_id == ep.id, QAResult.module == module.name))
                    db.add(
                        QAResult(
                            episode_id=ep.id, module=module.name, flags=result.flags,
                            details=result.details
                            | {"checks": [asdict(c) for c in result.checks], "flag_text": result.flag_text},
                            score=1.0 if result.score is None else result.score,
                            code_version=code, settings=settings,
                        )
                    )  # fmt: skip
                if result.segments is not None:
                    for s in result.segments:
                        s.code_version = code
                    _replace_auto_segments(db, ep.id, result.segments)
            db.commit()
    progress(total, total, "Done")
    return {"modules": [m.name for m in chosen], "episodes": len(episodes), "flagged": len(flagged)}


def _replace_auto_segments(db, episode_id: int, segments: list[Segment]) -> None:
    """Never overwrites labels a person has edited."""
    if db.exec(select(Segment).where(Segment.episode_id == episode_id, Segment.origin == "manual")).first():
        return
    old = db.exec(select(Segment).where(Segment.episode_id == episode_id)).all()
    if sorted((s.label, s.t_start, s.t_end) for s in old) == sorted((s.label, s.t_start, s.t_end) for s in segments):
        for s, new in zip(old, segments):
            s.code_version = new.code_version
            db.add(s)
        return
    # The labels changed, so verdicts on the old ones no longer say anything about them.
    db.exec(delete(LabelCheck).where(LabelCheck.episode_id == episode_id))
    db.exec(delete(Segment).where(Segment.episode_id == episode_id))
    db.add_all(segments)


def apply_suggestions(dataset_id: int) -> dict:
    """Keep every clean episode, reject every flagged one. Leaves earlier decisions alone."""
    counts = {"kept": 0, "rejected": 0}
    with session() as db:
        episodes = db.exec(select(Episode).where(Episode.dataset_id == dataset_id, Episode.status == "new")).all()
        for ep in episodes:
            results = db.exec(select(QAResult).where(QAResult.episode_id == ep.id)).all()
            if not results:
                continue
            ep.status = "rejected" if any(r.flags for r in results) else "kept"
            ep.decided_by = "auto"
            counts[ep.status] += 1
            db.add(ep)
        db.commit()
    return counts


# ---------- export ----------


def export(dataset_id: int, progress=_quiet, no_faces: bool = False) -> dict:
    """Writes the kept episodes as the next version of the dataset, then loads it back to check it.

    First-person video also needs `no_faces`: a person's word that no kept video shows a recognisable face.
    """
    with session() as db:
        dataset = db.get(Dataset, dataset_id)
        contributor = db.get(Contributor, dataset.contributor_id) if dataset.contributor_id else None
        episodes = list(db.exec(select(Episode).where(Episode.dataset_id == dataset_id).order_by(Episode.index)))
        ids = [e.id for e in episodes]
        segments = list(db.exec(select(Segment).where(Segment.episode_id.in_(ids)).order_by(Segment.t_start)))
        qa = list(db.exec(select(QAResult).where(QAResult.episode_id.in_(ids))))
        version = db.exec(select(func.max(Dataset.version)).where(Dataset.name == dataset.name)).one() + 1
    if dataset.kind != "raw":
        raise DatasetError("Export from the raw version, so every curated version has the same parent")
    kept = [e for e in episodes if e.status == "kept" and e.consent]
    if not kept:
        raise DatasetError("No episode is marked as kept (with consent), so there is nothing to export")
    robot = dataset.source == "teleop"
    if not robot:
        if unseen := video_export.not_watched(kept):
            raise DatasetError(
                f"Nobody has watched episode {', '.join(map(str, unseen))}. Faces are not detected automatically, "
                "so open each one on the dataset page, watch it and choose Keep"
            )
        if not no_faces:
            raise DatasetError("Confirm that no kept video shows a recognisable face, then export again")

    root = config.subdir("exports") / f"{dataset.name}_v{version}"
    if root.exists():  # left behind by an export that crashed before it was registered
        shutil.rmtree(root)
    try:
        progress(1, 4, f"Writing {len(kept)} episodes")
        if robot:
            _write_kept(dataset, episodes, kept, root)
        else:
            video_export.write(root, kept, segments, qa)
        progress(2, 4, "Attaching labels")
        new_index = {e.id: i for i, e in enumerate(kept)}
        removed = _removed(episodes, kept, qa)
        _write_labels(root, dataset, version, episodes, kept, new_index, segments, qa, contributor, removed)
        progress(3, 4, "Loading it back to check")
        if robot:
            _verify(root, sum(e.n_frames for e in kept), len(kept))
            result = _register_lerobot(
                root, dataset.name, version, "curated", dataset.id, True, "", _quiet, removed=removed
            )
        else:
            card = video_export.card(dataset, version, contributor, episodes, kept, segments, qa, removed)
            (root / "README.md").write_text(card)
            video_export.verify(root, kept)
            result = _register_videos(root, dataset, version, kept, removed)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise
    with session() as db:
        copies = db.exec(
            select(Episode).where(Episode.dataset_id == result["dataset_id"]).order_by(Episode.index)
        ).all()
        by_parent = {}
        for copy, original in zip(copies, kept, strict=True):
            copy.status, copy.decided_by, copy.parent_episode_id = "kept", original.decided_by, original.id
            copy.operator, copy.session = original.operator, original.session
            by_parent[original.id] = copy.id
            db.add(copy)
        for row in [*segments, *qa]:
            if row.episode_id in by_parent:
                values = row.model_dump(exclude={"id"}) | {"episode_id": by_parent[row.episode_id]}
                db.add(type(row)(**values))
        db.commit()
    return result | {"version": version, "dropped": len(episodes) - len(kept)}


def _register_videos(root: Path, parent: Dataset, version: int, kept: list[Episode], removed: dict) -> dict:
    files = pd.read_parquet(root / "episodes.parquet")["file"]
    with session() as db:
        dataset = Dataset(
            name=parent.name, version=version, kind="curated", parent_id=parent.id, source=parent.source,
            task=parent.task, root=str(root), fps=parent.fps, removed=removed,
        )  # fmt: skip
        db.add(dataset)
        db.flush()
        for i, (e, file) in enumerate(zip(kept, files, strict=True)):
            copied = e.model_dump(include={"source", "fps", "n_frames", "duration_s", "task", "consent", "checksum"})
            db.add(Episode(dataset_id=dataset.id, index=i, uri=str(root / file), **copied))
        db.commit()
        return {"dataset_id": dataset.id, "episodes": len(kept)}


def _write_kept(dataset: Dataset, episodes: list[Episode], kept: list[Episode], root: Path) -> None:
    from lerobot.datasets.dataset_tools import delete_episodes, modify_tasks
    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    repo_id = f"local/{root.name}"
    keep = {e.index for e in kept}
    drop = [e.index for e in episodes if e.index not in keep]
    if drop:
        source = LeRobotDataset(f"local/{Path(dataset.root).name}", root=dataset.root)
        delete_episodes(source, drop, output_dir=root, repo_id=repo_id)
    else:
        copy_tree(Path(dataset.root), root)
    tasks = {i: e.task for i, e in enumerate(kept) if e.task}
    originals = open_folder(dataset.root).episodes["tasks"]
    if any(list(originals.loc[e.index]) != [e.task] for e in kept if e.task):
        modify_tasks(LeRobotDataset(repo_id, root=root), episode_tasks=tasks)


def _removed(episodes, kept, qa) -> dict:
    """Which flaws this version leaves out. Together with robot trials: what removing them did."""
    dropped = {e.id for e in episodes} - {e.id for e in kept}
    flags: dict[int, set[str]] = {i: set() for i in dropped}
    for r in qa:
        if r.episode_id in dropped:
            flags[r.episode_id].update(r.flags)
    names = sorted(set().union(*flags.values()))
    return {
        "episodes": len(dropped),
        "of": len(episodes),
        "flags": {n: sum(n in f for f in flags.values()) for n in names},
        "unflagged": sum(not f for f in flags.values()),
        "checks": {m: sorted({r.code_version or "unknown" for r in qa if r.module == m}) for m in sorted({r.module for r in qa})},
    }


def _write_labels(root, dataset, version, episodes, kept, new_index, segments, qa, contributor, removed) -> None:
    """Labels go next to the data. Policies such as ACT ignore them, so training input is unchanged."""
    out = root / "meta/datalab"
    out.mkdir(parents=True)
    rows = [
        {"episode_index": new_index[s.episode_id]}
        | {k: getattr(s, k) for k in ("t_start", "t_end", "label", "text", "origin")}
        for s in segments
        if s.episode_id in new_index
    ]
    columns = ["episode_index", "t_start", "t_end", "label", "text", "origin"]
    pd.DataFrame(rows, columns=columns).to_parquet(out / "segments.parquet", index=False)
    flags: dict[int, list[str]] = {}
    for r in qa:
        flags.setdefault(r.episode_id, []).extend(r.flags)
    manifest = {
        "name": dataset.name,
        "version": version,
        "parent": {"version": dataset.version, "folder": Path(dataset.root).name},
        "created_at": now().isoformat(),
        "recording": {
            "contributor": contributor.code if contributor else None,
            "consent_version": contributor.consent_version if contributor else None,
            "protocol_version": dataset.protocol_version or None,
            "hardware": dataset.hardware or None,
            "robot_type": dataset.robot_type,
        },
        # Export refuses first-person video without this confirmation. Robot recordings aren't asked.
        "faces": "a person watched every video and found none" if dataset.source == "egocentric" else "not checked",
        "removed": removed,
        "kept": [
            {"index": new_index[e.id], "parent_index": e.index, "checksum": e.checksum}
            | {"operator": e.operator or None, "session": e.session or None}
            for e in kept
        ],
        "dropped": [
            {
                "parent_index": e.index,
                "operator": e.operator or None,
                "session": e.session or None,
                "reason": e.status if e.status != "kept" else "no_consent",
                "flags": sorted(set(flags.get(e.id, []))),
            }
            for e in episodes
            if e.id not in new_index
        ],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))


def _verify(root: Path, frames: int, episodes: int) -> None:
    """Reads the export the way training does, including decoding video at the edges."""
    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    loaded = LeRobotDataset(f"local/{root.name}", root=root)
    if (loaded.num_frames, loaded.num_episodes) != (frames, episodes):
        raise DatasetError(
            f"Export check failed: expected {episodes} episodes / {frames} frames, "
            f"found {loaded.num_episodes} / {loaded.num_frames}"
        )
    for i in (0, frames // 2, frames - 1):
        loaded[i]
