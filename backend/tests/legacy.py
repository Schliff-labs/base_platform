"""Rewrites a v3.0 dataset in the older v2.1 layout: one data file and one video per episode."""

import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

from datalab.core.lerobot_io import LeRobotFolder


def to_v21(src: Path, dst: Path, second_camera: str | None = None) -> None:
    folder = LeRobotFolder(src)
    info = json.loads((src / "meta/info.json").read_text())
    cameras = {c: (c, "null") for c in folder.cameras}
    if second_camera:  # a mirrored copy, so mixing the two up would show
        first = folder.cameras[0]
        cameras[second_camera] = (first, "hflip")
        info["features"][second_camera] = info["features"][first]
    data = pd.concat(pd.read_parquet(f) for f in sorted((src / "data").glob("**/*.parquet")))
    meta, stats = [], []
    for index, ep in folder.episodes.iterrows():
        out = dst / f"data/chunk-000/episode_{index:06d}.parquet"
        out.parent.mkdir(parents=True, exist_ok=True)
        data[data.episode_index == index].to_parquet(out, index=False)
        for camera, (source, effect) in cameras.items():
            clip = folder.clip(index, source)
            out = dst / f"videos/chunk-000/{camera}/episode_{index:06d}.mp4"
            out.parent.mkdir(parents=True, exist_ok=True)
            cut = ["-vf", effect, "-frames:v", str(ep["length"]), "-c:v", "libx264", "-qp", "0", "-preset", "ultrafast"]
            subprocess.run(["ffmpeg", "-v", "error", *clip.seek, "-i", clip.path, *cut, "-an", out], check=True)
        meta.append({"episode_index": int(index), "tasks": list(ep["tasks"]), "length": int(ep["length"])})
        nested: dict = {}
        for key in (k for k in ep.index if k.startswith("stats/")):
            _, feature, name = key.split("/")
            value = ep[key]
            nested.setdefault(feature, {})[name] = json.loads(json.dumps(value, default=lambda v: np.asarray(v).tolist()))
        if second_camera:
            nested[second_camera] = nested[folder.cameras[0]]
        stats.append({"episode_index": int(index), "stats": nested})
    tasks = pd.read_parquet(src / "meta/tasks.parquet")
    names = [{"task_index": int(i), "task": t} for t, i in tasks["task_index"].items()]
    for name, rows in (("episodes", meta), ("episodes_stats", stats), ("tasks", names)):
        out = dst / f"meta/{name}.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    for key in ("data_files_size_in_mb", "video_files_size_in_mb"):
        info.pop(key, None)
    info |= {
        "codebase_version": "v2.1",
        "total_chunks": 1,
        "total_videos": len(meta) * len(cameras),
        "data_path": "data/chunk-{episode_chunk:03d}/episode_{episode_index:06d}.parquet",
        "video_path": "videos/chunk-{episode_chunk:03d}/{video_key}/episode_{episode_index:06d}.mp4",
    }
    (dst / "meta/info.json").write_text(json.dumps(info))
