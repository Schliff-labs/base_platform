"""Reads an iPhone Pro recording: video, LiDAR depth and where the phone was, frame by frame.

The folder is what the free app Stray Scanner exports (MIT licence, github.com/strayrobots/scanner, docs/format.md):

    rgb.mp4            the video
    depth/000000.png   distance in millimetres, 256 x 192, one per frame
    confidence/...     0, 1 or 2 per depth pixel. 2 is best
    odometry.csv       time, phone position and rotation, and lens values per frame

Everything returned here is in metres. Camera axes: x right, y down, z into the scene. World: y is up.
"""

import csv
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


class CaptureError(ValueError):
    pass


@dataclass
class Frame:
    index: int
    t: float  # seconds since the recording started
    rgb: np.ndarray  # height x width x 3, uint8
    depth: np.ndarray  # metres, lower resolution than rgb. 0 = not measured
    confidence: np.ndarray  # same size as depth
    lens: tuple[float, float, float, float]  # fx, fy, cx, cy in rgb pixels
    rotation: np.ndarray  # 3 x 3, camera to world
    position: np.ndarray  # of the camera, in the world


def _rotation(x: float, y: float, z: float, w: float) -> np.ndarray:
    n = np.sqrt(x * x + y * y + z * z + w * w)
    if n < 1e-9:
        raise CaptureError("odometry.csv holds an empty rotation")
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])  # fmt: skip


class PhoneCapture:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        for name in ("rgb.mp4", "odometry.csv", "depth"):
            if not (self.folder / name).exists():
                raise CaptureError(
                    f"{self.folder} has no {name}. Export the recording with Stray Scanner, unzipped"
                )
        with (self.folder / "odometry.csv").open() as f:
            rows = csv.DictReader(f, skipinitialspace=True)
            self.poses = [{k.strip(): v for k, v in row.items() if k} for row in rows]
        if not self.poses:
            raise CaptureError("odometry.csv is empty")
        self.t0 = float(self.poses[0]["timestamp"])

    def __len__(self) -> int:
        return len(self.poses)

    @property
    def fps(self) -> float:
        span = float(self.poses[-1]["timestamp"]) - self.t0
        return (len(self.poses) - 1) / span if span > 0 else 30.0

    def _lens(self, pose: dict) -> tuple[float, float, float, float]:
        if pose.get("fx"):
            return tuple(float(pose[k]) for k in ("fx", "fy", "cx", "cy"))
        m = np.loadtxt(self.folder / "camera_matrix.csv", delimiter=",")  # recordings from older app versions
        return m[0, 0], m[1, 1], m[0, 2], m[1, 2]

    def frames(self) -> Iterator[Frame]:
        video = cv2.VideoCapture(str(self.folder / "rgb.mp4"))
        # The lens values and depth belong to the picture as stored, so a rotation tag must not turn it.
        video.set(cv2.CAP_PROP_ORIENTATION_AUTO, 0)
        try:
            for i, pose in enumerate(self.poses):
                ok, bgr = video.read()
                if not ok:
                    if i == 0:
                        raise CaptureError("rgb.mp4 can't be read")
                    return  # the video is a frame or two shorter than the pose list
                name = f"{int(pose['frame']):06d}.png"
                depth = cv2.imread(str(self.folder / "depth" / name), cv2.IMREAD_UNCHANGED)
                if depth is None:
                    continue
                confidence = cv2.imread(str(self.folder / "confidence" / name), cv2.IMREAD_UNCHANGED)
                yield Frame(
                    index=i,
                    t=float(pose["timestamp"]) - self.t0,
                    rgb=cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB),
                    depth=depth.astype(np.float32) / 1000,
                    confidence=np.full(depth.shape, 2, np.uint8) if confidence is None else confidence,
                    lens=self._lens(pose),
                    rotation=_rotation(*(float(pose[k]) for k in ("qx", "qy", "qz", "qw"))),
                    position=np.array([float(pose[k]) for k in ("x", "y", "z")]),
                )
        finally:
            video.release()
