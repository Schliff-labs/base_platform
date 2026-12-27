"""Where the finger of an SO-101 is on the table, and which motor angles bring it somewhere.

The arm turns around one upright axis and moves in one upright plane, so its position is a short formula. Lengths
come from the published SO-101 model. Where the arm stands, and how far its angles are off, is learned from the angles
at a few touched points.

Table positions are centimetres as in track.py, seen from above: x to the right, y towards the viewer. Heights are
centimetres above the table. Angles are degrees, as LeRobot reports them.
"""

from dataclasses import dataclass

import numpy as np

from datalab.core.lerobot_io import DatasetError
from datalab.push.fit import least_squares

JOINTS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll")
LIMITS = np.array([105, 95, 92, 92])  # degrees either way, a little inside the arm's own

# Everything that is learned: (start value, how far off it may be).
SHAPE = {
    "lift0": (14.0, 8.0), "elbow0": (-2.2, 8.0), "wrist0": (0.0, 8.0),  # degrees
    "upper": (11.6, 0.3), "fore": (13.5, 0.3), "hand": (15.9, 1.0),  # centimetres
    "out": (3.0, 0.3), "high": (11.7, 1.0),  # shoulder in front of the turning axis, and above the table
}  # fmt: skip
STEEP, FLAT = (
    80,
    20,
)  # degrees the hand points down: as steep as the reach allows, so it stays clear of the object


@dataclass
class Arm:
    x: float  # where the turning axis stands on the table
    y: float
    heading: float  # degrees
    lift0: float
    elbow0: float
    wrist0: float
    upper: float
    fore: float
    hand: float
    out: float
    high: float

    def finger(self, angles) -> np.ndarray:
        """Motor angles -> x, y, height of the finger tip. One pose or many."""
        pan, lift, elbow, wrist = np.moveaxis(np.asarray(angles, float)[..., :4], -1, 0)
        a = np.radians(lift + self.lift0)  # upper arm, from upright
        f = np.radians(lift + elbow + self.elbow0)  # forearm, down from level
        g = np.radians(lift + elbow + wrist + self.wrist0)  # hand, down from level
        far = self.out + self.upper * np.sin(a) + self.fore * np.cos(f) + self.hand * np.cos(g)
        height = self.high + self.upper * np.cos(a) - self.fore * np.sin(f) - self.hand * np.sin(g)
        way = np.radians(pan + self.heading)
        return np.stack([self.x + far * np.cos(way), self.y + far * np.sin(way), height], -1)

    def reach(self, x: float, y: float, height: float) -> np.ndarray | None:
        """x, y, height -> pan, lift, elbow and wrist angles, or None where the arm can't go."""
        far = np.hypot(x - self.x, y - self.y)
        pan = (np.degrees(np.arctan2(y - self.y, x - self.x)) - self.heading + 180) % 360 - 180
        for down in np.arange(STEEP, FLAT - 0.5, -0.5):
            g = np.radians(down)
            u = far - self.out - self.hand * np.cos(g)
            v = height - self.high + self.hand * np.sin(g)
            d = np.hypot(u, v)
            if not abs(self.upper - self.fore) + 0.5 < d < 0.97 * (self.upper + self.fore):
                continue
            # Two sides and the line between their ends: the elbow points up.
            bend = np.arccos(np.clip((self.upper**2 + d**2 - self.fore**2) / (2 * self.upper * d), -1, 1))
            a = np.arctan2(u, v) - bend
            f = np.arctan2(self.upper * np.cos(a) - v, u - self.upper * np.sin(a))
            lift = np.degrees(a) - self.lift0
            elbow = np.degrees(f) - self.elbow0 - lift
            angles = np.array([pan, lift, elbow, down - self.wrist0 - lift - elbow])
            if (np.abs(angles) < LIMITS).all():
                return angles
        return None


def learn_arm(angles: np.ndarray, points: np.ndarray) -> tuple[Arm, np.ndarray]:
    """The arm from motor angles (n x 4 or more) at points of the table it touched (n x 2).

    Returns it together with how far each point is off, in centimetres.
    """
    if len(points) < 5:
        raise DatasetError("Touch at least 5 points")
    start, spread = np.array(list(SHAPE.values())).T
    target = np.c_[points, np.zeros(len(points))]

    def off(p):
        # A touch is good to about 3 mm. The published shape is trusted within `spread`.
        return np.concatenate([(Arm(*p).finger(angles) - target).ravel() / 0.3, (p[3:] - start) / spread])

    best = None
    for heading in range(0, 360, 45):
        reached = Arm(0, 0, heading, *start).finger(angles)[:, :2]
        p = least_squares(off, np.concatenate([(points - reached).mean(0), [heading], start]))
        if best is None or np.sum(off(p) ** 2) < np.sum(off(best) ** 2):
            best = p
    arm = Arm(*(float(v) for v in best))
    return arm, np.linalg.norm(arm.finger(angles) - target, axis=1)
