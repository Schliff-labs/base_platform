"""Reads LeRobot v2.1 datasets by writing a v3.0 copy. The original folder is never changed.

Uses the steps of LeRobot's own converter one by one. Its `convert_dataset` is
avoided on purpose: it replaces the source folder and uploads to the Hub.
"""

import json
from pathlib import Path

from datalab import config  # noqa: F401  (offline mode, before LeRobot loads)
from datalab.core.lerobot_io import DatasetError


def format_version(root: Path) -> str:
    try:
        return str(json.loads((root / "meta/info.json").read_text()).get("codebase_version", "?"))
    except (OSError, ValueError):
        return "?"


def v21_to_v30(src: Path, dst: Path) -> None:
    import datasets
    from lerobot.datasets import DEFAULT_DATA_FILE_SIZE_IN_MB, DEFAULT_VIDEO_FILE_SIZE_IN_MB, aggregate_stats
    from lerobot.datasets.io_utils import write_episodes, write_stats
    from lerobot.scripts import convert_dataset_v21_to_v30 as steps

    try:
        info = json.loads((src / "meta/info.json").read_text())
        _require_complete(src, info)
        steps.convert_info(src, dst, DEFAULT_DATA_FILE_SIZE_IN_MB, DEFAULT_VIDEO_FILE_SIZE_IN_MB)
        steps.convert_tasks(src, dst)
        data = steps.convert_data(src, dst, DEFAULT_DATA_FILE_SIZE_IN_MB)
        videos = steps.convert_videos(src, dst, DEFAULT_VIDEO_FILE_SIZE_IN_MB)
        stats = steps.legacy_load_episodes_stats(src)
        # LeRobot's version of this step leaves a copy of the metadata in the shared Hugging Face cache.
        rows = list(steps.generate_episode_metadata_dict(steps.legacy_load_episodes(src), data, stats, videos))
        write_episodes(datasets.Dataset.from_list(rows), dst)
        write_stats(aggregate_stats(list(stats.values())), dst)
    except DatasetError:
        raise
    except Exception as exc:
        raise DatasetError(f"Converting this v2.1 dataset failed: {type(exc).__name__}: {exc}") from exc


def _require_complete(src: Path, info: dict) -> None:
    """The converter numbers files by position, so one missing file would shift every later episode."""
    for name in ("episodes.jsonl", "episodes_stats.jsonl", "tasks.jsonl"):
        if not (src / "meta" / name).is_file():
            raise DatasetError(f"This v2.1 dataset is incomplete: meta/{name} is missing")
    lines = (src / "meta/episodes.jsonl").read_text().splitlines()
    expected = sorted(json.loads(line)["episode_index"] for line in lines if line.strip())
    if expected != list(range(len(expected))):
        raise DatasetError("This v2.1 dataset has gaps in its episode numbers")
    folders = {"data": "data/*/*.parquet"}
    folders |= {k: f"videos/*/{k}/*.mp4" for k, f in info["features"].items() if f["dtype"] == "video"}
    for what, pattern in folders.items():
        found = sorted(int(p.stem.rpartition("_")[2]) for p in src.glob(pattern))
        if found != expected:
            missing = sorted(set(expected) - set(found))[:5]
            raise DatasetError(f"This v2.1 dataset is incomplete: {what} files don't match its episodes (missing: {missing})")
