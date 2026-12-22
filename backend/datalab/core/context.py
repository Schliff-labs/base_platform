"""What a module gets to work with: the episode's signals and frames, plus dataset-wide baselines."""

import threading
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from datalab import config
from datalab.core.lerobot_io import Signals, open_folder
from datalab.core.models import Dataset, Episode
from datalab.core.video import Clip, sample_frames

WORKERS = 6


class Context:
    def __init__(self, dataset: Dataset, episodes: Iterable[Episode]):
        self.dataset = dataset
        self.episodes = list(episodes)
        self.data_dir: Path = config.DATA_DIR
        self._cache: dict[str, Any] = {}
        self._key_locks: dict[str, threading.Lock] = {}
        self._lock = threading.Lock()

    @property
    def folder(self):
        return open_folder(self.dataset.root)

    def cameras(self, ep: Episode) -> list[str]:
        return self.folder.cameras if ep.source == "teleop" else ["video"]

    def clip(self, ep: Episode, camera: str) -> Clip:
        if ep.source == "teleop":
            return self.folder.clip(ep.index, camera)
        return Clip(Path(ep.uri), 0.0, ep.duration_s, ep.fps)

    def signals(self, ep: Episode) -> Signals | None:
        return self.folder.signals(ep.index) if ep.source == "teleop" else None

    def frames(self, ep: Episode, camera: str, fps: float = 5) -> np.ndarray:
        return sample_frames(self.clip(ep, camera), fps)

    def _once(self, key: str, compute: Callable[[], Any]) -> Any:
        """Compute a value once. One lock per key: a population may depend on another cached value."""
        with self._lock:
            lock = self._key_locks.setdefault(key, threading.Lock())
        with lock:
            if key not in self._cache:
                self._cache[key] = compute()
            return self._cache[key]

    def population(self, key: str, measure: Callable[[Episode], Any]) -> dict[int, Any]:
        """`measure` applied to every episode of the dataset, computed once per run."""

        def compute():
            with ThreadPoolExecutor(WORKERS) as pool:
                return dict(zip([ep.id for ep in self.episodes], pool.map(measure, self.episodes)))

        return self._once(f"population:{key}", compute)

    def joint_range(self) -> tuple[np.ndarray, np.ndarray]:
        """(low, span) per joint over the whole dataset, so thresholds don't depend on units."""

        def compute():
            state = np.concatenate([self.signals(e).state for e in self.episodes])
            low, high = np.nanpercentile(state, [0.5, 99.5], axis=0)
            return low, np.maximum(high - low, 1e-6)

        return self._once("joint_range", compute)
