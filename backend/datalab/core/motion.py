"""Motion and gripper measurements shared by qa_motion and segment_grasp.

Everything is expressed as a fraction of each joint's range in the dataset, so
the same thresholds work for degrees, radians or LeRobot's normalized units.
Gripper convention (SO-100/SO-101): larger value = more open.
"""

from dataclasses import dataclass

import numpy as np

from datalab.core.context import Context
from datalab.core.models import Episode

HOLD_GAP = 0.08  # command is this far below the measured position: something blocks the jaws
HOLD_MIN_S = 0.4
OPEN_LEVEL = 0.35


@dataclass
class Motion:
    speed: np.ndarray  # arm speed per frame, joint ranges per second
    jitter: float  # share of velocity energy above 4 Hz
    max_jump: float  # largest one-frame change in the commanded action
    grip: np.ndarray | None  # measured gripper opening, 0..1
    holds: list[tuple[int, int]]  # frame ranges [a, b) where an object is held
    has_grip_signal: bool


def runs(mask: np.ndarray, min_len: int, bridge: int = 0) -> list[tuple[int, int]]:
    """Runs of True as [start, end), joining gaps of up to `bridge` frames."""
    edges = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    found: list[tuple[int, int]] = []
    for a, b in zip(edges[::2], edges[1::2]):
        if found and a - found[-1][1] <= bridge:
            found[-1] = (found[-1][0], int(b))
        else:
            found.append((int(a), int(b)))
    return [(a, b) for a, b in found if b - a >= min_len]


def measure(ep: Episode, ctx: Context) -> Motion:
    sig = ctx.signals(ep)
    low, span = ctx.joint_range()
    g = sig.gripper
    state = (sig.state - low) / span
    action = (sig.action - low) / span if sig.action is not None else None
    arm = [i for i in range(state.shape[1]) if i != g]

    velocity = np.diff(state[:, arm], axis=0) * ep.fps
    speed = np.linalg.norm(velocity, axis=1)
    energy = np.abs(np.fft.rfft(velocity - velocity.mean(0), axis=0)) ** 2
    freq = np.fft.rfftfreq(len(velocity), 1 / ep.fps)
    jitter = float(energy[freq > 4].sum() / max(energy.sum(), 1e-12))
    max_jump = float(np.abs(np.diff(action[:, arm], axis=0)).max()) if action is not None else 0.0

    grip, holds = None, []
    if g is not None:
        grip = state[:, g]
        if action is not None:
            still = np.abs(np.gradient(grip)) < 1 / 30
            blocked = (grip - action[:, g] > HOLD_GAP) & still
            holds = runs(blocked, int(HOLD_MIN_S * ep.fps), bridge=3)
    return Motion(
        np.r_[speed, speed[-1:]], jitter, max_jump, grip, holds, g is not None and action is not None
    )


def population(ctx: Context) -> dict[int, Motion]:
    return ctx.population("motion", lambda ep: measure(ep, ctx))


def main_hold(motion: Motion) -> tuple[int, int] | None:
    return max(motion.holds, key=lambda h: h[1] - h[0], default=None)
