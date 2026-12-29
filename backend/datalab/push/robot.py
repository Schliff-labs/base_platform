"""Runs a push policy on an SO-101 follower. No leader arm.

set_up   you touch five points on the table with the closed gripper, moving the arm by hand
push     a camera above the table sees the object, the policy decides, the arm moves

The arm stops when the object is lost, when it would leave its reach, and on Ctrl+C.
"""

import json
import threading
import time
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Protocol

import cv2
import numpy as np

from datalab import config
from datalab.core.lerobot_io import DatasetError
from datalab.push.arm import JOINTS, Arm, learn_arm
from datalab.push.learn import STEP_S, STOP_CM, Policy
from datalab.push.track import (
    SIZE,
    SUCCESS_CM,
    Table,
    apply,
    area_of,
    find_note,
    find_object,
    inner_corners,
    read_table,
    same_table,
)

FINGER_CM = 1.0  # half the width of the closed gripper's tip
PUSH_CM = 1.5  # height of the tip while pushing
CLEAR_CM = 9.0  # height of the tip while moving over the object
SPEED = 5.0  # centimetres per second at most. A person pushes at about 7
TICKS = 20  # commands per second
SIDEWAYS = 50  # degrees the finger may be off from behind the object before it lifts and starts again
LOST_S = 2.0
FIT_CM = 1.3  # how far a touched point may be off


class Robot(Protocol):
    def read(self) -> np.ndarray: ...  # five joint angles, in the order of JOINTS

    def send(self, angles: np.ndarray) -> None: ...


Camera = Callable[[], np.ndarray]  # a BGR picture


class SO101:
    """The real arm, through LeRobot's driver."""

    def __init__(self, port: str, name: str):
        try:
            from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig
        except ImportError as exc:
            raise DatasetError("Install the robot extra first: uv sync --extra robot --extra hands") from exc
        # No joint jumps by more than 8 degrees per command, whatever this code asks for.
        self.arm = SO101Follower(SO101FollowerConfig(port=port, id=name, max_relative_target=8.0))
        try:
            self.arm.bus.connect()
        except Exception as exc:  # the driver raises many kinds
            raise DatasetError(
                f"No arm on {port}: {exc}. Find the port with: uv run --extra robot lerobot-find-port"
            ) from exc
        ready = bool(self.arm.calibration) and self.arm.is_calibrated
        self.arm.bus.disconnect(disable_torque=False)
        if not ready:
            raise DatasetError(
                f"The arm {name} is not calibrated, or its calibration is another arm's. Run:\n"
                f"  uv run --extra robot lerobot-calibrate --robot.type=so101_follower --robot.port={port} --robot.id={name}"
            )
        self.arm.connect(calibrate=False)
        self.fixed: dict[str, float] = {}

    def loose(self) -> None:
        self.arm.bus.disable_torque()

    def hold(self) -> None:
        """Keeps gripper and hand rotation where they are now, and switches the motors on without a jump."""
        now = self.arm.bus.sync_read("Present_Position")
        self.arm.bus.sync_write("Goal_Position", now)
        self.arm.bus.enable_torque()
        self.fixed = {"gripper.pos": now["gripper"]}

    def read(self) -> np.ndarray:
        now = self.arm.bus.sync_read("Present_Position", num_retry=2)
        return np.array([now[j] for j in JOINTS])

    def send(self, angles: np.ndarray) -> None:
        self.arm.send_action({f"{j}.pos": float(a) for j, a in zip(JOINTS, angles, strict=True)} | self.fixed)

    def close(self) -> None:
        self.arm.disconnect()


class Overhead:
    """A camera above the table. An iPhone shows up here as a camera of the Mac (Continuity Camera)."""

    def __init__(self, number: int):
        self.video = cv2.VideoCapture(number)
        self.video.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
        self.video.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
        self.newest: np.ndarray | None = None
        self.taken = 0.0
        self.open = True
        # Read all the time: otherwise the pictures queue up and the arm acts on old ones.
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        time.sleep(2)  # let it settle its brightness
        if self.newest is None:
            self.close()
            raise DatasetError(
                f"Camera {number} gives no picture. Try another number, or allow the terminal to use it."
            )

    def _read(self) -> None:
        while self.open:
            ok, image = self.video.read()
            if ok:
                self.newest, self.taken = image, time.monotonic()
            else:
                time.sleep(0.05)

    def __call__(self) -> np.ndarray:
        if time.monotonic() - self.taken > 1:
            raise DatasetError("The camera stopped")
        scale = SIZE / max(self.newest.shape[:2])
        return cv2.resize(self.newest, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

    def close(self) -> None:
        self.open = False
        self.reader.join(timeout=2)
        self.video.release()


# ---------- set-up ----------


def setup_path() -> Path:
    return config.subdir("push") / "arm.json"


def places(table: Table) -> np.ndarray:
    """Where to touch: the inner corner of every card, and the middle of the note."""
    return np.array([*inner_corners(table.cards), table.note])


def picture(table: Table, points: np.ndarray, out: Path) -> None:
    image = table.image.copy()
    for i, p in enumerate(apply(np.linalg.inv(table.to_cm), points), 1):
        at = (int(p[0]), int(p[1]))
        cv2.circle(image, at, 5, (40, 40, 235), -1, cv2.LINE_AA)
        cv2.circle(image, at, 16, (40, 40, 235), 2, cv2.LINE_AA)
        cv2.putText(
            image,
            str(i),
            (at[0] + 18, at[1] - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.1,
            (40, 40, 235),
            3,
            cv2.LINE_AA,
        )
    cv2.imwrite(str(out), image)


def out_of_reach(arm: Arm, table: Table, radius: float = 3.6) -> np.ndarray:
    """Places between the cards that the finger can't get to at both heights."""
    low, high = area_of(table.cards)
    margin = radius + FINGER_CM
    spots = [(x, y) for x in np.linspace(low[0], high[0], 7) for y in np.linspace(low[1], high[1], 7)]
    ring = margin * np.array([[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) * 0.7
    return np.array([
        s for s in spots if any(arm.reach(*(s + d), h) is None for d in ring for h in (PUSH_CM, CLEAR_CM))
    ])  # fmt: skip


def set_up(
    robot: Robot, table: Table, wait: Callable[[str], None], say: Callable[[str], None] = print
) -> Arm:
    """`wait` shows a text and returns when the person is ready."""
    points = places(table)

    def touch(i: int) -> np.ndarray:
        wait(f"Point {i + 1} of {len(points)}: move the tip there by hand, hold still, press Enter")
        return np.median([robot.read() for _ in range(10)], 0)

    angles = [touch(i) for i in range(len(points))]
    while True:
        arm, off = learn_arm(np.array(angles), points)
        say("Off by " + ", ".join(f"{d * 10:.0f} mm" for d in off) + " at the points you touched.")
        if off.max() <= FIT_CM:
            break
        say(f"Only point {off.argmax() + 1} again, the others are kept.")
        angles[off.argmax()] = touch(off.argmax())
    if len(gaps := out_of_reach(arm, table)):
        say(
            f"The arm can't reach {len(gaps)} of 49 places between the cards. Move its base closer and do this again."
        )
    else:
        say("The arm can reach the whole area between the cards.")
    data = {
        "arm": asdict(arm),
        "cards": table.cards.tolist(),
        "roll": float(np.median([a[4] for a in angles])),
    }
    setup_path().write_text(json.dumps(data))
    cv2.imwrite(str(setup_path().with_name("setup.png")), table.image)
    return arm


def load_set_up(image: np.ndarray) -> tuple[Table, Arm, float]:
    """The table in this picture, in the centimetres of the set-up, matched by the wood grain. The cards may move."""
    if not setup_path().exists() or not setup_path().with_name("setup.png").exists():
        raise DatasetError("Do the set-up first: datalab push-setup")
    saved, before = json.loads(setup_path().read_text()), cv2.imread(str(setup_path().with_name("setup.png")))
    table = read_table(before)
    match = same_table(image, before)
    note = find_note(
        image, apply(np.linalg.inv(match), apply(np.linalg.inv(table.to_cm), table.cards.reshape(-1, 2)))
    )
    if note is None:
        raise DatasetError("The yellow note was not found. Is the arm in front of it?")
    to_cm = table.to_cm @ match
    return (
        Table(image, to_cm, table.cards, apply(to_cm, note), table.error),
        Arm(**saved["arm"]),
        saved["roll"],
    )


# ---------- pushing ----------


class Pusher:
    def __init__(self, robot: Robot, camera: Camera, arm: Arm, roll: float, table: Table, policy: Policy,
                 clock=time.monotonic, sleep=time.sleep):  # fmt: skip
        self.robot, self.camera, self.arm, self.roll = robot, camera, arm, roll
        self.table, self.policy = table, policy
        self.clock, self.sleep = clock, sleep
        self.at = arm.finger(robot.read())  # where the finger is meant to be
        self.sag = np.zeros(4)  # what has to be added so that the arm really gets there
        self.last: np.ndarray | None = None
        middle = np.array(table.image.shape[1::-1]) / 2
        self.per_cm = 1 / np.linalg.norm(np.diff(apply(table.to_cm, [middle, middle + (1, 0)]), axis=0))

    # -- seeing --

    def look(self) -> np.ndarray | None:
        """Middle of the object in centimetres."""
        size = self.policy.radius * self.per_cm
        if self.last is None:
            seen = find_object(self.camera(), (size * 0.85, size * 1.15))
        else:
            seen = find_object(self.camera(), (size * 0.85, size * 1.15), near=self.last)
        if seen is None:
            return None
        self.last = seen
        return apply(self.table.to_cm, seen[:2])

    def find(self) -> np.ndarray:
        """Like `look`, but gives up with an error after a while."""
        start = self.clock()
        while (thing := self.look()) is None:
            if self.clock() - start > LOST_S:
                raise DatasetError("The camera lost the object")
            self.sleep(0.05)
        return thing

    # -- moving --

    def step(self, target: np.ndarray) -> None:
        """One small move, TICKS times a second."""
        angles = self.arm.reach(*target)
        if angles is None:
            raise DatasetError(f"The arm can't reach {target[0]:.0f}, {target[1]:.0f} cm")
        self.at = target
        self.robot.send(np.append(angles + self.sag, self.roll))
        self.sleep(1 / TICKS)
        # The motors hang a little under the arm's weight. Learn how much and lift by it.
        self.sag = np.clip(self.sag + 0.1 * (angles - self.robot.read()[:4]), -8, 8)

    def go(self, target, speed: float = SPEED * 2) -> None:
        start, target = self.at, np.asarray(target, float)
        n = max(1, int(np.ceil(np.linalg.norm(target - start) / speed * TICKS)))
        for k in range(1, n + 1):
            self.step(start + (target - start) * k / n)

    def lift(self) -> None:
        self.go([*self.at[:2], max(CLEAR_CM, self.at[2])])

    def clear_view(self) -> None:
        """Up and back towards the base, so that the camera sees the object."""
        self.lift()
        base = np.array([self.arm.x, self.arm.y])
        way = self.at[:2] - base
        for far in (12, 15, 18, 21):
            spot = [*(base + way / np.linalg.norm(way) * far), CLEAR_CM]
            if far < np.linalg.norm(way) and self.arm.reach(*spot) is not None:
                return self.go(spot)

    def get_behind(self, thing: np.ndarray, note: np.ndarray) -> None:
        """Over the object, down behind it, and up to its edge."""
        away = (thing - note) / np.linalg.norm(thing - note)
        touch = self.policy.radius + FINGER_CM
        self.lift()
        self.go([*(thing + away * (touch + 1.5)), CLEAR_CM])
        self.go([*self.at[:2], PUSH_CM])
        self.go([*(thing + away * touch), PUSH_CM], SPEED)

    def push(self, seconds: float = 60, say: Callable[[str], None] = print) -> float:
        """Pushes the object onto the note. Returns how far from the middle of the note it ends, in centimetres."""
        note, touch = self.table.note, self.policy.radius + FINGER_CM
        start = self.clock()
        try:
            thing = self.find()
            say(f"The object is {np.linalg.norm(thing - note):.1f} cm from the note.")
            if np.linalg.norm(thing - note) > STOP_CM:
                self.get_behind(thing, note)
            while np.linalg.norm((thing := self.find()) - note) > STOP_CM and self.clock() - start < seconds:
                finger = self.at[:2]
                gap = np.linalg.norm(finger - thing)
                ahead, behind = note - thing, finger - thing
                off = np.degrees(np.arccos(np.clip(-ahead @ behind / np.linalg.norm(ahead) / gap, -1, 1)))
                if off > SIDEWAYS or gap > touch + 1.5:
                    say("The finger slipped off. Starting again from behind.")
                    self.get_behind(thing, note)
                    continue
                move = self.policy(thing, thing + behind / gap * self.policy.radius, note)
                move = move - behind / gap * max(0, gap - touch) * 0.5  # stay in touch
                move *= min(1, SPEED * STEP_S / max(np.linalg.norm(move), 1e-9))
                self.go([*(finger + move), PUSH_CM], SPEED)
        finally:
            self.clear_view()  # also after Ctrl+C or an error
        left = float(np.linalg.norm(self.find() - note))
        say(
            f"The object is now {left:.1f} cm from the note: {'on the note' if left < SUCCESS_CM else 'missed'}."
        )
        return left
