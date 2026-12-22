"""Read-only access to a LeRobot v3.0 dataset folder, without loading torch."""

import hashlib
import json
from dataclasses import dataclass
from functools import cached_property, lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from datalab.core.video import Clip


class DatasetError(ValueError):
    pass


@dataclass
class Signals:
    t: np.ndarray
    state: np.ndarray | None
    action: np.ndarray | None
    names: list[str]

    @property
    def gripper(self) -> int | None:
        return next((i for i, n in enumerate(self.names) if "gripper" in n.lower()), None)


class LeRobotFolder:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        info = self.root / "meta/info.json"
        if not info.is_file():
            raise DatasetError(f"No LeRobot dataset at {self.root} (meta/info.json is missing)")
        self.info = json.loads(info.read_text())
        version = str(self.info.get("codebase_version", "?"))
        if not version.startswith("v3."):
            raise DatasetError(
                f"This dataset is in format {version}; v3.x is needed. Convert it with "
                "python -m lerobot.scripts.convert_dataset_v21_to_v30"
            )
        self.fps = float(self.info["fps"])

    @cached_property
    def episodes(self) -> pd.DataFrame:
        files = sorted((self.root / "meta/episodes").glob("**/*.parquet"))
        if not files:
            raise DatasetError("The dataset has no episode metadata. Was the recording finalized?")
        table = pd.concat([pd.read_parquet(f) for f in files])
        return table.set_index("episode_index", drop=False).sort_index()

    @cached_property
    def data(self) -> pd.DataFrame:
        files = sorted((self.root / "data").glob("**/*.parquet"))
        wanted = ["episode_index", "frame_index", "timestamp", "observation.state", "action"]
        keep = [c for c in wanted if c in self.info["features"]]
        return pd.concat([pd.read_parquet(f, columns=keep) for f in files], ignore_index=True)

    @cached_property
    def _rows(self) -> dict[int, np.ndarray]:
        return self.data.groupby("episode_index").indices

    @cached_property
    def cameras(self) -> list[str]:
        return [
            k
            for k, f in self.info["features"].items()
            if f["dtype"] == "video" and not (f.get("info") or {}).get("video.is_depth_map")
        ]

    def signals(self, index: int) -> Signals:
        rows = self.data.iloc[self._rows[index]].sort_values("frame_index")

        def column(name):
            return np.stack(rows[name]).astype(float) if name in rows else None

        feature = self.info["features"].get("observation.state") or self.info["features"].get("action") or {}
        names = feature.get("names") or []
        if isinstance(names, dict):  # some datasets nest them: {"motors": [...]}
            names = next(iter(names.values()), [])
        return Signals(
            rows["timestamp"].to_numpy(float), column("observation.state"), column("action"), [str(n) for n in names]
        )

    def clip(self, index: int, camera: str) -> Clip:
        ep = self.episodes.loc[index]
        rel = self.info["video_path"].format(
            video_key=camera,
            chunk_index=int(ep[f"videos/{camera}/chunk_index"]),
            file_index=int(ep[f"videos/{camera}/file_index"]),
        )
        start = float(ep[f"videos/{camera}/from_timestamp"])
        return Clip(self.root / rel, start, float(ep[f"videos/{camera}/to_timestamp"]) - start, self.fps)

    def checksum(self, index: int) -> str:
        """Covers the episode's robot signals and the video files it lives in."""
        digest = hashlib.sha256()
        sig = self.signals(index)
        for array in (sig.t, sig.state, sig.action):
            if array is not None:
                digest.update(array.tobytes())
        for camera in self.cameras:
            clip = self.clip(index, camera)
            digest.update(f"{camera}:{clip.start:.6f}:{file_sha256(clip.path)}".encode())
        return digest.hexdigest()


def file_sha256(path: Path) -> str:
    stat = path.stat()
    return _sha256(path, stat.st_mtime_ns, stat.st_size)


@lru_cache(maxsize=512)
def _sha256(path: Path, _mtime: int, _size: int) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


@lru_cache(maxsize=8)
def open_folder(root: str) -> LeRobotFolder:
    """Cached: dataset versions are never modified after they are registered."""
    return LeRobotFolder(root)
