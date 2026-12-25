"""Where each finger was, in real centimetres, from an iPhone Pro recording.

1. MediaPipe finds 21 points per hand in the picture. It gives no usable distance from the camera.
2. The LiDAR gives that distance, so each point becomes a position in metres in front of the camera.
3. The phone's own position turns this into a position in the room, which doesn't move when the head does.

A point whose distance can't be trusted is left empty, never guessed. LiDAR sees surfaces only: a fingertip behind
another finger would get that finger's distance, so points that lie far from the rest of the hand are dropped.
"""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from datalab.config import subdir
from datalab.core.phone_capture import Frame, PhoneCapture

JOINTS = 21
INDEX_TIP = 8
BONES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11), (11, 12),
         (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]  # fmt: skip
PATCH = 1  # depth pixels around the point: a 3 x 3 patch covers about a fingertip
MIN_CONFIDENCE = 1
NEAR, FAR = 0.1, 1.5  # metres. Hands outside this range aren't the wearer's
HAND_DEPTH = 0.13  # no part of a hand is further than this from its middle, along the view
MIN_POINTS = 8  # fewer measured points than this say too little about where the hand is

# Holding still, for the ruler check.
HOLD_SPEED = 0.03  # metres per second
HOLD_SECONDS = 0.7
HOLD_GAP = 0.05  # two holds closer together than this are the same place

Detect = Callable[[np.ndarray, int], list[tuple[str, np.ndarray]]]  # rgb, ms -> [(side, 21 x 2 pixels)]


@dataclass
class Hand:
    frame: int
    t: float
    side: str
    pixels: np.ndarray  # 21 x 2, in the video
    camera: np.ndarray  # 21 x 3, metres from the camera. NaN = not measured
    world: np.ndarray  # 21 x 3, metres in the room. NaN = not measured


def detector() -> Detect:
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    from datalab.modules.qa_hands import model_path

    hands = vision.HandLandmarker.create_from_options(
        vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model_path())),
            num_hands=2,
            running_mode=vision.RunningMode.VIDEO,
        )
    )

    def detect(rgb: np.ndarray, ms: int) -> list[tuple[str, np.ndarray]]:
        h, w = rgb.shape[:2]
        found = hands.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ms)
        # MediaPipe's documentation says sides are named for a mirrored selfie. On a real recording from the back of
        # the hand the name was right as it is, so it is used unchanged.
        return [
            (side[0].category_name.lower(), np.array([[p.x * w, p.y * h] for p in points]))
            for side, points in zip(found.handedness, found.hand_landmarks, strict=True)
        ]

    detect.close = hands.close
    return detect


def measure_depth(frame: Frame, pixels: np.ndarray) -> np.ndarray:
    """Distance along the view for each point, in metres. NaN where the LiDAR can't be trusted."""
    dh, dw = frame.depth.shape
    h, w = frame.rgb.shape[:2]
    out = np.full(len(pixels), np.nan)
    for i, (u, v) in enumerate(pixels):
        x, y = int(u * dw / w), int(v * dh / h)
        if not (0 <= x < dw and 0 <= y < dh):
            continue
        area = np.s_[max(0, y - PATCH) : y + PATCH + 1, max(0, x - PATCH) : x + PATCH + 1]
        good = frame.depth[area][frame.confidence[area] >= MIN_CONFIDENCE]
        good = good[(good > NEAR) & (good < FAR)]
        if len(good):
            # The nearer part of the patch is the finger; the rest may be the table behind it.
            out[i] = np.percentile(good, 25)
    if np.isfinite(out).sum() < MIN_POINTS:
        return np.full(len(pixels), np.nan)
    out[np.abs(out - np.nanmedian(out)) > HAND_DEPTH] = np.nan
    return out


def lift(frame: Frame, side: str, pixels: np.ndarray) -> Hand:
    fx, fy, cx, cy = frame.lens
    z = measure_depth(frame, pixels)
    camera = np.column_stack([(pixels[:, 0] - cx) / fx * z, (pixels[:, 1] - cy) / fy * z, z])
    return Hand(frame.index, frame.t, side, pixels, camera, camera @ frame.rotation.T + frame.position)


def _path(folder: Path, name: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    return folder / name


def process(
    folder: Path, out: Path | None = None, detect: Detect | None = None, progress=lambda *a: None
) -> dict:
    """Writes hands.parquet and a video that shows the hands next to their position in the room."""
    capture = PhoneCapture(folder)
    out = out or subdir("hands3d") / Path(folder).name
    detect = detect or detector()
    hands: list[Hand] = []
    seen, frames, writer = 0, 0, None
    video = _path(out, "hands.mp4")
    try:
        for frame in capture.frames():
            found = [lift(frame, side, pixels) for side, pixels in detect(frame.rgb, round(frame.t * 1000))]
            hands += found
            seen += bool(found)
            frames += 1
            picture = draw(frame, found)
            if writer is None:
                size = picture.shape[1], picture.shape[0]
                writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), capture.fps, size)
            writer.write(picture)
            if frames % 30 == 0:
                progress(frames, len(capture), "Finding hands")
    finally:
        if writer:
            writer.release()
        if close := getattr(detect, "close", None):
            close()
    table(hands).to_parquet(out / "hands.parquet", index=False)
    points = np.array([np.isfinite(h.world[:, 0]).mean() for h in hands])
    return {
        "frames": frames,
        "hand_in_view": round(seen / max(frames, 1), 3),
        "points_measured": round(float(points.mean()), 3) if len(points) else 0.0,
        "holds": holds(hands),
        "folder": str(out),
    }


def table(hands: list[Hand]) -> pd.DataFrame:
    """One row per hand and joint. Empty coordinates mean the point was seen but its distance was not measured."""
    columns = ["frame", "t", "side", "joint", "u", "v", "cam_x", "cam_y", "cam_z", "x", "y", "z"]
    rows = [
        (h.frame, h.t, h.side, j, *h.pixels[j], *h.camera[j], *h.world[j])
        for h in hands
        for j in range(len(h.pixels))
    ]
    return pd.DataFrame(rows, columns=columns)


# ---------- the ruler check ----------


def holds(hands: list[Hand], joint: int = INDEX_TIP) -> list[dict]:
    """Places where an index fingertip stayed still, in order. Touching two marks gives two of them."""
    found = []
    for side in ("left", "right"):
        track = [(h.t, h.world[joint]) for h in hands if h.side == side and np.isfinite(h.world[joint]).all()]
        if len(track) < 3:
            continue
        t, p = np.array([a for a, _ in track]), np.array([b for _, b in track])
        # Compared over a third of a second, so sensor noise from frame to frame doesn't look like movement.
        later = np.searchsorted(t, t + 0.33).clip(max=len(t) - 1)
        dt = t[later] - t
        speed = np.where(dt > 0.15, np.linalg.norm(p[later] - p, axis=1) / np.maximum(dt, 1e-6), np.inf)
        start = None
        for i in range(len(t) + 1):
            still = i < len(t) and speed[i] < HOLD_SPEED and (i == 0 or t[i] - t[i - 1] < 0.3)
            if still and start is None:
                start = i
            elif not still and start is not None:
                end = later[i - 1]
                if t[end] - t[start] >= HOLD_SECONDS:
                    middle = np.median(p[start : end + 1], axis=0)
                    found.append({"side": side, "from": float(t[start]), "to": float(t[end]), "at": middle})
                start = None
    return sorted(found, key=lambda h: h["from"])


def ruler(hands: list[dict]) -> dict | None:
    """The distance between the first two different places the same finger held still."""
    for i, a in enumerate(hands):
        for b in hands[i + 1 :]:
            gap = float(np.linalg.norm(a["at"] - b["at"]))
            if a["side"] == b["side"] and gap > HOLD_GAP:
                return {"cm": gap * 100, "first": (a["from"], a["to"]), "second": (b["from"], b["to"])}
    return None


# ---------- picture ----------

LIME, GREY, RED = (94, 243, 198), (130, 130, 130), (122, 138, 255)  # BGR


def draw(frame: Frame, hands: list[Hand], width: int = 960) -> np.ndarray:
    """The video frame with the hands on it. Lime: measured in centimetres. Red: seen, but its distance is unknown."""
    scale = width / frame.rgb.shape[1]
    view = cv2.resize(
        cv2.cvtColor(frame.rgb, cv2.COLOR_RGB2BGR), None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
    )
    view = view[: view.shape[0] // 2 * 2, : view.shape[1] // 2 * 2].copy()
    for hand in hands:
        points = [tuple(int(c * scale) for c in p) for p in hand.pixels]
        known = np.isfinite(hand.world[:, 0])
        for a, b in BONES:
            cv2.line(view, points[a], points[b], LIME if known[a] and known[b] else GREY, 2, cv2.LINE_AA)
        for p, ok in zip(points, known, strict=True):
            cv2.circle(view, p, 4, LIME if ok else RED, -1, cv2.LINE_AA)
    lines = [f"{frame.t:6.1f} s"]
    for hand in hands:
        tip = hand.world[INDEX_TIP] * 100
        where = "not measured" if np.isnan(tip).any() else "x {:.0f}  y {:.0f}  z {:.0f} cm".format(*tip)
        lines.append(f"{hand.side} index: {where}")
    cv2.rectangle(view, (0, 0), (430, 16 + 26 * len(lines)), (17, 16, 15), -1)
    for i, line in enumerate(lines):
        cv2.putText(
            view, line, (12, 28 + 26 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (239, 237, 237), 1, cv2.LINE_AA
        )
    return view
