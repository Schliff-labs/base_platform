"""A drawn table with cards, note, object and hand, and a pretend arm standing at it. No camera and no robot needed."""

import subprocess

import cv2
import numpy as np

from datalab.push.arm import SHAPE, Arm
from datalab.push.track import CARD_CM, apply

CARDS = [(0.0, 0.0), (28.0, 0.3), (0.4, 31.5), (28.2, 31.2)]  # upper left corners
NOTE = np.array([22.0, 12.0])
RADIUS = 3.5
SKIN, WOOD = (150, 170, 225), (60, 140, 190)


def _grain(h: int, w: int) -> np.ndarray:
    rng = np.random.default_rng(3)
    noise = cv2.resize(
        rng.normal(0, 1, (h // 6, w // 14)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC
    )
    knots = np.zeros((h, w), np.float32)
    for _ in range(90):
        at = (int(rng.integers(w)), int(rng.integers(h)))
        cv2.ellipse(knots, at, (int(rng.integers(3, 14)), int(rng.integers(2, 7))), 0, 0, 360, -40, -1)
    return np.clip(
        np.array(WOOD) + (noise * 9 + cv2.GaussianBlur(knots, (0, 0), 1))[..., None], 0, 255
    ).astype(np.uint8)


_WOOD = _grain(960, 540)


def table_to_picture(shift=(0.0, 0.0), turn: float = 0.0) -> np.ndarray:
    """Centimetres -> pixels, for a phone that is slightly tilted, moved and turned."""
    c, s = np.cos(np.radians(turn)), np.sin(np.radians(turn))
    move = np.array([[c, -s, 80 + shift[0]], [s, c, 180 + shift[1]], [0, 0, 1]])
    return np.array([[1, 0.01, 0], [0, 1, 0], [0, 1e-4, 1]]) @ move @ np.diag([12.0, 12.0, 1.0])


def draw(to_px: np.ndarray, thing=None, finger=None, arm=None) -> np.ndarray:
    still = table_to_picture()
    image = cv2.warpPerspective(
        _WOOD, to_px @ np.linalg.inv(still), (540, 960), borderMode=cv2.BORDER_REFLECT
    )

    def fill(points, colour):
        cv2.fillPoly(image, [np.round(apply(to_px, points) * 16).astype(np.int32)], colour, cv2.LINE_AA, 4)

    def box(x, y, w, h, colour):
        fill(np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], float), colour)

    def disc(middle, r, colour):
        a = np.linspace(0, 2 * np.pi, 90)
        fill(np.asarray(middle) + r * np.stack([np.cos(a), np.sin(a)], 1), colour)

    w, h = CARD_CM
    for x, y in CARDS:
        box(x, y, w, h, (245, 245, 245))
        box(x + 0.4, y + 0.4, w - 0.8, h - 0.8, (150, 60, 50))
    box(*(NOTE - 1.8), 3.6, 3.6, (150, 240, 250))
    if thing is not None:
        disc(thing, RADIUS, (240, 240, 240))
        disc(thing, RADIUS * 0.6, (200, 205, 205))
    if finger is not None:
        for k in range(12):  # a hand coming from the lower left
            disc(np.asarray(finger) + np.array([-0.5, 0.8]) * k, 0.9 + 0.12 * k, SKIN)
    if arm is not None:  # a dark arm between its base and the finger
        a, b = np.asarray(arm[0]), np.asarray(arm[1])
        side = np.array([-(b - a)[1], (b - a)[0]]) / max(np.linalg.norm(b - a), 1e-9)
        fill(np.array([a + side, b + side * 0.8, b - side * 0.8, a - side]), (40, 40, 40))
    return image


def slide(thing: np.ndarray, finger: np.ndarray, touch: float) -> np.ndarray:
    gap = thing - finger
    far = np.linalg.norm(gap)
    return thing + gap / max(far, 1e-9) * max(0, touch - far)


def record_push(path, start, bend: float = 0.0, seed: int = 0, seconds: float = 4.0):
    """A video of a hand pushing the object to the note, held by a shaky hand. Returns the object's true path."""
    rng, n = np.random.default_rng(seed), int(seconds * 30)
    thing, shift, true = np.array(start, float), np.zeros(2), []
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        "540x960",
        "-r",
        "30",
        "-i",
        "-",
    ]
    with subprocess.Popen(
        [*cmd, "-pix_fmt", "yuv420p", "-crf", "16", str(path)], stdin=subprocess.PIPE
    ) as out:
        for i in range(n):
            shift = shift * 0.98 + rng.normal(0, 1.0, 2)
            way = NOTE - thing
            left = np.linalg.norm(way)
            finger = None
            if 15 <= i < n - 20:
                turn = bend * np.sin(i / n * np.pi)
                c, s = np.cos(turn), np.sin(turn)
                ahead = np.array([[c, -s], [s, c]]) @ way / max(left, 1e-9)
                thing = thing + ahead * min(0.2, left * 0.12)
                finger = thing - ahead * (RADIUS + 0.9)
            true.append(thing.copy())
            out.stdin.write(draw(table_to_picture(shift, shift[0] * 0.05), thing, finger).tobytes())
    return np.array(true)


class PretendArm:
    """Stands below the table. Its angles are off and its links a little longer than published, like a real one."""

    FINGER = 1.0

    def __init__(self, thing, camera_sees_arm: bool = True):
        shape = {k: v[0] for k, v in SHAPE.items()}
        shape |= {"lift0": 18.0, "elbow0": -6.0, "wrist0": 3.0, "upper": 11.7, "hand": 16.6, "high": 12.2}
        self.true = Arm(17.0, 47.0, -88.0, **shape)
        self.angles = np.append(self.true.reach(17, 32, 14), 0.0)
        self.thing, self.sees_arm = np.array(thing, float), camera_sees_arm
        self.t, self.lowest, self.hidden = 0.0, 99.0, False
        self.to_px = table_to_picture()

    def touch(self, x: float, y: float) -> None:
        self.angles = np.append(self.true.reach(x, y, 0.0), 0.0)

    def read(self) -> np.ndarray:
        return self.angles + np.random.default_rng(int(self.t * 1000)).normal(0, 0.05, 5)

    def send(self, angles) -> None:
        goal = np.asarray(angles, float) + [0, 1.2, 0.8, 0.4, 0]  # it hangs under its own weight
        for _ in range(4):  # and follows with a delay
            self.angles = self.angles + 0.2 * (goal - self.angles)
            tip = self.true.finger(self.angles)
            self.lowest = min(self.lowest, tip[2])
            if tip[2] < 5:
                self.thing = slide(self.thing, tip[:2], RADIUS + self.FINGER)

    def camera(self) -> np.ndarray:
        tip = self.true.finger(self.angles)[:2]
        arm = ((self.true.x, self.true.y), tip) if self.sees_arm else None
        return draw(self.to_px, None if self.hidden else self.thing, arm=arm)

    def clock(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.t += seconds
