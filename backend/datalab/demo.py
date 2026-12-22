"""Datasets with known defects, to check that the QA modules catch what they should.

`plant_defects` copies a real dataset and damages chosen episodes. `synthetic`
draws a small pick-and-place dataset from scratch, for tests without downloads.
"""

import json
from pathlib import Path

import cv2
import numpy as np

from datalab import config  # noqa: F401  (offline mode, before LeRobot loads)
from datalab.core.lerobot_io import LeRobotFolder
from datalab.core.video import _run, probe

DEFECTS = ("blurry", "too_dark", "jerky", "command_jump", "failed_grasp", "too_short", "idle")


def _create(out: Path, fps: int, features: dict, robot: str | None):
    from lerobot.configs.video import RGBEncoderConfig
    from lerobot.datasets.lerobot_dataset import LeRobotDataset

    return LeRobotDataset.create(
        f"local/{out.name}", fps=fps, features=features, root=out, robot_type=robot,
        rgb_encoder=RGBEncoderConfig(vcodec="h264"),
        # Encode while adding frames instead of writing a PNG per frame first. The queue holds a
        # whole episode, because LeRobot drops frames when it is full.
        streaming_encoding=True, encoder_queue_maxsize=2000,
    )  # fmt: skip


def _all_frames(clip) -> np.ndarray:
    info = probe(clip.path)
    raw = _run(
        ["ffmpeg", "-v", "error", *clip.seek, "-i", str(clip.path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    )
    return np.frombuffer(raw, np.uint8).reshape(-1, info["height"], info["width"], 3)


def damage(defect, state, action, frames, grip, rng):
    n = len(state)
    span = np.maximum(state.max(0) - state.min(0), 1e-6)
    arm = [i for i in range(state.shape[1]) if i != grip]
    if defect == "blurry":
        frames = {k: [cv2.GaussianBlur(f, (0, 0), 6) for f in v] for k, v in frames.items()}
    elif defect == "too_dark":
        frames = {k: [(f * 0.15).astype(np.uint8) for f in v] for k, v in frames.items()}
    elif defect == "jerky":
        shake = rng.normal(0, 0.03, (n, len(arm))) * span[arm]
        state[:, arm] += shake
        action[:, arm] += shake
    elif defect == "command_jump":
        action[n // 2 : n // 2 + 2, arm[0]] += 0.6 * span[arm[0]]
    elif defect == "failed_grasp":  # the jaws close on nothing, so they follow the command
        state[:, grip] = np.minimum(state[:, grip], np.maximum(action[:, grip], state[:, grip].min()))
    elif defect == "too_short":
        cut = int(n * 0.35)
        state, action, frames = state[:cut], action[:cut], {k: v[:cut] for k, v in frames.items()}
    elif defect == "idle":  # the operator hesitates before starting
        wait = np.r_[np.zeros(int(n * 1.6), int), np.arange(n)]
        state, action, frames = state[wait], action[wait], {k: [v[i] for i in wait] for k, v in frames.items()}
    return state, action, frames


def plant_defects(src: Path, out: Path, episodes: int = 20, clean: int = 13, progress=lambda *a: None) -> dict:
    """First `clean` episodes stay as recorded, the rest get one defect each. Returns {episode: defect}."""
    folder = LeRobotFolder(src)
    if out.exists():
        raise FileExistsError(f"{out} already exists")
    count = min(episodes, len(folder.episodes))
    rng = np.random.default_rng(0)
    # Shuffle which episodes are damaged, so position gives nothing away.
    order = rng.permutation(count)
    planted = {int(ep): DEFECTS[i % len(DEFECTS)] for i, ep in enumerate(sorted(order[clean:]))}
    keys = ["observation.state", "action", *folder.cameras]
    features = {k: {f: folder.info["features"][k][f] for f in ("dtype", "shape", "names")} for k in keys}
    for f in features.values():
        f["shape"] = tuple(f["shape"])
    dataset = _create(out, int(folder.fps), features, folder.info.get("robot_type"))
    for index in range(count):
        progress(index, count, planted.get(index, "clean"))
        sig = folder.signals(index)
        state, action = sig.state.copy(), sig.action.copy()
        frames = {c: list(_all_frames(folder.clip(index, c))) for c in folder.cameras}
        if index in planted:
            state, action, frames = damage(planted[index], state, action, frames, sig.gripper, rng)
        n = min(len(state), *(len(v) for v in frames.values()))
        task = next(iter(folder.episodes.loc[index, "tasks"]))
        for i in range(n):
            images = {c: v[i] for c, v in frames.items()}
            dataset.add_frame(
                {"observation.state": state[i].astype(np.float32), "action": action[i].astype(np.float32)}
                | images
                | {"task": task}
            )
        dataset.save_episode()
    dataset.finalize()
    (out / "planted_defects.json").write_text(json.dumps(planted, indent=2))
    return planted


def synthetic(out: Path, episodes: int = 6, seconds: float = 4, fps: int = 30) -> None:
    """A drawn arm picks up a square and puts it down. Clean demonstrations only."""
    names = ["shoulder_pan.pos", "shoulder_lift.pos", "elbow_flex.pos", "gripper.pos"]
    vector = {"dtype": "float32", "shape": (4,), "names": names}
    image = {"dtype": "video", "shape": (120, 160, 3), "names": ["height", "width", "channels"]}
    features = {"observation.state": vector, "action": vector, "observation.images.front": image}
    dataset = _create(out, fps, features, "synthetic")
    rng = np.random.default_rng(1)
    texture = rng.integers(90, 200, (120, 160, 3), np.uint8)
    for _ in range(episodes):
        n = int(seconds * fps * rng.uniform(0.9, 1.1))
        t = np.linspace(0, 1, n)
        goal = rng.uniform(0.8, 1.0)
        # Smooth out-and-back arm motion: over the object at t=.35, over the box at t=.7.
        pan = np.interp(t, [0, 0.35, 0.45, 0.7, 0.8, 1], [0, 40, 40, -40, -40, 0]) * goal
        pan = np.convolve(np.pad(pan, 7, mode="edge"), np.ones(15) / 15, mode="valid")
        lift = 30 * np.sin(np.pi * t)
        command = np.interp(t, [0, 0.15, 0.2, 0.36, 0.4, 0.76, 0.8, 0.88, 0.92, 1], [0, 0, 30, 30, 0, 0, 30, 30, 0, 0])
        held = (t > 0.38) & (t < 0.775)
        grip = np.where(held, np.maximum(command, 8), command)
        action = np.stack([pan, lift, -lift, command], 1).astype(np.float32)
        state = np.stack([pan, lift, -lift, grip], 1).astype(np.float32)
        for i in range(n):
            frame = texture.copy()
            x, y = int(80 + pan[i]), int(90 - lift[i])
            cv2.line(frame, (80, 119), (x, y), (30, 30, 30), 4)
            block = (x, y + 6) if held[i] else ((80 + int(40 * goal), 84) if t[i] < 0.5 else (80 - int(40 * goal), 84))
            cv2.rectangle(frame, (block[0] - 5, block[1] - 5), (block[0] + 5, block[1] + 5), (230, 80, 140), -1)
            dataset.add_frame(
                {"observation.state": state[i], "action": action[i], "observation.images.front": frame}
                | {"task": "put the pink square in the box"}
            )
        dataset.save_episode()
    dataset.finalize()
