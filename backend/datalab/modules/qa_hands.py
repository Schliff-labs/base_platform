"""Egocentric video only: are the hands in view? Uses the MediaPipe hand landmarker."""

import threading
import urllib.request
from pathlib import Path

from datalab.config import subdir
from datalab.core.registry import Check, ModuleResult, register

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
MIN_SHARE = 0.5


def model_path() -> Path:
    path = subdir("models") / "hand_landmarker.task"
    if not path.exists():
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URL, tmp)
        tmp.rename(path)
    return path


@register
class QaHands:
    name = "qa_hands"
    title = "QA hands"
    stage = "qa"
    sources = ("egocentric",)
    description = "Share of frames with a hand in view"

    def __init__(self):
        self._lock = threading.Lock()
        self._detector = None

    def _load(self):
        from mediapipe.tasks.python import BaseOptions, vision

        options = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model_path())), num_hands=2
        )
        return vision.HandLandmarker.create_from_options(options)

    def run(self, episode, ctx) -> ModuleResult:
        try:
            import mediapipe as mp
        except ImportError:
            return ModuleResult(details={"skipped": "install the hands extra: uv sync --extra hands"})
        frames = ctx.frames(episode, "video", fps=2)
        with self._lock:  # the detector is not thread-safe
            self._detector = self._detector or self._load()
            seen = [
                bool(self._detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=f.copy())).hand_landmarks)
                for f in frames
            ]
        share = sum(seen) / max(len(seen), 1)
        flags = ["hands_not_visible"] if share < MIN_SHARE else []
        return ModuleResult(
            round(share, 3),
            flags,
            [Check("Hands in view", round(share, 2), not flags)],
            {"hands_not_visible": f"hands seen {share:.0%}"},
            {"hands_visible_share": round(share, 3), "frames": len(seen)},
        )
