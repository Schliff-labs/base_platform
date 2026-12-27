"""The tracked pushes of a dataset: one JSON file and one checked video per episode, in data/push/."""

import json
import shutil
from pathlib import Path

from sqlmodel import select

from datalab import config
from datalab.core.db import session
from datalab.core.lerobot_io import DatasetError
from datalab.core.models import Dataset, Episode


def folder(dataset: Dataset) -> Path:
    return config.subdir("push") / f"{dataset.name}_v{dataset.version}"


def load(dataset: Dataset) -> dict | None:
    path = folder(dataset) / "pushes.json"
    return json.loads(path.read_text()) if path.exists() else None


def track(dataset_id: int, progress) -> dict:
    """Follows object and hand in every video that isn't rejected."""
    from datalab.push.track import area_of, follow_all

    with session() as db:
        dataset = db.get(Dataset, dataset_id)
        episodes = _usable(db, dataset_id)
    if not episodes:
        raise DatasetError("Every video is rejected, or consent is missing")
    out, new = folder(dataset), folder(dataset).with_suffix(".new")
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir(parents=True)
    try:
        checked = [new / f"checked_{e.index}.mp4" for e in episodes]
        table, tracks = follow_all([Path(e.uri) for e in episodes], checked, progress)
        data = {
            "cards": table.cards.round(2).tolist(),
            "area": area_of(table.cards).round(2).tolist(),
            "tracks": [{"episode": e.index} | t.to_json() for e, t in zip(episodes, tracks, strict=True)],
        }
        (new / "pushes.json").write_text(json.dumps(data))
        shutil.rmtree(out, ignore_errors=True)
        new.rename(out)
    finally:
        shutil.rmtree(new, ignore_errors=True)
    return {"pushes": len(tracks)}


def for_training(dataset: Dataset, out: Path) -> None:
    """Writes the pushes a run learns from into its folder, so a later change doesn't alter what it was trained on."""
    data = load(dataset)
    if data is None:
        raise DatasetError("Find the paths first: open the dataset and choose Find the paths")
    with session() as db:
        keep = {e.index for e in _usable(db, dataset.id)}
    data["tracks"] = [t for t in data["tracks"] if t["episode"] in keep]
    if not data["tracks"]:
        raise DatasetError("Every tracked push is rejected, or consent is missing")
    out.mkdir(parents=True, exist_ok=True)
    (out / "pushes.json").write_text(json.dumps(data))


def _usable(db, dataset_id: int) -> list[Episode]:
    query = select(Episode).where(
        Episode.dataset_id == dataset_id, Episode.status != "rejected", Episode.consent
    )
    return list(db.exec(query.order_by(Episode.index)))
