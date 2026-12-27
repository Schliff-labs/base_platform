"""From phone videos taken from above to positions in centimetres.

The table needs four playing cards lying flat (they give the scale), a yellow note (the goal) and a white round
object. The phone may move: every frame is lined up with one reference picture of the table, using the wood grain.
"""

import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from datalab.core.lerobot_io import DatasetError
from datalab.core.video import probe
from datalab.push.fit import least_squares

CARD_CM = (5.9, 9.1)  # width and height of one playing card
SIZE = 960  # frames are scaled to this many pixels on the long side
OBJECT_CM = (2.0, 6.0)  # radius the object may have
MIN_ARC = 0.35  # share of the object's edge that has to be visible while following it
FIRST_ARC = 0.6  # and to find it in the first place: the sides of a card can look like part of a circle
TOUCH_CM = (
    0.3,
    1.2,
)  # skin this far outside the object's edge is touching it. Closer in is the object itself
SUCCESS_CM = 3.0  # the object is on the note when its middle is this close

Rect = np.array([[0, 0], [1, 0], [1, 1], [0, 1]]) * CARD_CM


def apply(h: np.ndarray, points) -> np.ndarray:
    points = np.asarray(points, float)
    return cv2.perspectiveTransform(points.reshape(-1, 1, 2), h).reshape(points.shape)


def frames(path: Path) -> Iterator[np.ndarray]:
    """BGR frames, scaled down, turned the way the phone was held."""
    probe(path)  # a clear error for a broken file
    scale = f"scale='if(gt(iw,ih),{SIZE},-2)':'if(gt(iw,ih),-2,{SIZE})'"
    base = ["ffmpeg", "-v", "error", "-i", str(path), "-vf", scale]
    png = subprocess.run(
        [*base, "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True, check=True
    )
    h, w = cv2.imdecode(np.frombuffer(png.stdout, np.uint8), cv2.IMREAD_COLOR).shape[:2]
    cmd = [*base, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        try:
            while len(raw := proc.stdout.read(w * h * 3)) == w * h * 3:
                yield np.frombuffer(raw, np.uint8).reshape(h, w, 3)
        finally:
            proc.kill()


# ---------- what lies on the table ----------


def _white(image: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return ((hsv[..., 1] < 80) & (hsv[..., 2] > 130)).astype(np.uint8)


def _corners(contour: np.ndarray) -> np.ndarray | None:
    """Corners of a card, from straight lines along its sides, because its real corners are round."""
    box = cv2.boxPoints(cv2.minAreaRect(contour))
    points = contour[:, 0].astype(float)
    lines = []
    for a, b in zip(box, np.roll(box, -1, 0), strict=True):
        along = (points - a) @ (b - a) / max(np.sum((b - a) ** 2), 1e-9)
        normal = np.array([-(b - a)[1], (b - a)[0]]) / max(np.linalg.norm(b - a), 1e-9)
        near = points[
            (along > 0.2) & (along < 0.8) & (np.abs((points - a) @ normal) < 0.12 * np.linalg.norm(b - a))
        ]
        if len(near) < 8:
            return None
        vx, vy, x, y = cv2.fitLine(near.astype(np.float32), cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        lines.append((np.array([x, y]), np.array([vx, vy])))
    out = []
    for (p, u), (q, v) in zip([lines[-1], *lines[:-1]], lines, strict=True):
        m = np.array([u, -v]).T
        if abs(np.linalg.det(m)) < 0.2:
            return None
        out.append(p + u * np.linalg.solve(m, q - p)[0])
    return np.array(out)


def find_cards(image: np.ndarray) -> list[np.ndarray]:
    """Whole cards in the picture, each as four corners. Corner 0 to 1 is a short side."""
    h, w = image.shape[:2]
    mask = cv2.morphologyEx(_white(image), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    found = []
    for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
        x, y, cw, ch = cv2.boundingRect(c)
        area = cv2.contourArea(c)
        if area < 0.004 * h * w or area > 0.1 * h * w or min(x, y) < 2 or x + cw > w - 2 or y + ch > h - 2:
            continue
        (_, _), (a, b), _ = cv2.minAreaRect(c)
        long, short = max(a, b), min(a, b)
        if not 1.25 < long / short < 1.9 or area / (a * b) < 0.9:
            continue
        q = _corners(c)
        if q is None:
            continue
        if np.linalg.norm(q[1] - q[0]) > np.linalg.norm(q[2] - q[1]):
            q = np.roll(q, -1, 0)
        found.append(q)
    return found


def find_note(image: np.ndarray, inside: np.ndarray) -> np.ndarray | None:
    """Middle of the yellow note: paler and brighter than the wood around it. `inside` limits where to look."""
    hsv = cv2.cvtColor(cv2.GaussianBlur(image, (3, 3), 0), cv2.COLOR_BGR2HSV)
    area = np.zeros(image.shape[:2], np.uint8)
    cv2.fillConvexPoly(area, cv2.convexHull(inside.astype(np.int32)), 1)
    yellow = (hsv[..., 0] > 20) & (hsv[..., 0] < 40) & (hsv[..., 1] > 30) & (hsv[..., 2] > 170) & (area > 0)
    if yellow.sum() < 50:
        return None
    # Wood can be yellow too. The note is one even patch, so split the yellow parts by how pale they are and take
    # the largest part that is still a filled square.
    best = None
    for limit in (80, 100, 120, 140, 160, 255):
        mask = cv2.morphologyEx(
            (yellow & (hsv[..., 1] < limit)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5))
        )
        n, _, stats, middle = cv2.connectedComponentsWithStats(mask)
        for k in range(1, n):
            _, _, w, h, size = stats[k]
            square = 0.7 < w / h < 1.4 and size / (w * h) > 0.75 and 300 < size < 0.01 * mask.size
            if square and (best is None or size > best[0]):
                best = (size, middle[k])
    return best and best[1]


def find_object(
    image: np.ndarray, radius: tuple[float, float], near: np.ndarray | None = None, reach: float = 30
):
    """The white round object as (x, y, radius) in pixels, found from the visible part of its edge."""
    mask = cv2.morphologyEx(_white(image), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    x0 = y0 = 0
    if near is not None:  # only look around where it just was
        r = int(radius[1] + reach + 4)
        x0, y0 = max(0, int(near[0]) - r), max(0, int(near[1]) - r)
        mask = mask[y0 : y0 + 2 * r, x0 : x0 + 2 * r]
    best, rng = None, np.random.default_rng(0)
    for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
        if len(c) < 2 * radius[0]:
            continue
        p = c[:, 0].astype(float)
        a, b, d = p[rng.integers(len(p), size=(3, 400))]
        # The circle through three points of the outline, for 400 random triples at once.
        u, v = b - a, d - a
        cross = 2 * (u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0])
        ok = np.abs(cross) > 1e-6
        u, v, a, cross = u[ok], v[ok], a[ok], cross[ok]
        uu, vv = (u**2).sum(1), (v**2).sum(1)
        off = np.stack([v[:, 1] * uu - u[:, 1] * vv, u[:, 0] * vv - v[:, 0] * uu], 1) / cross[:, None]
        middle, size = a + off, np.linalg.norm(off, axis=1)
        good = (size > radius[0]) & (size < radius[1])
        if near is not None:
            good &= np.linalg.norm(middle + (x0, y0) - near[:2], axis=1) < reach
        for m, s in zip(middle[good], size[good], strict=True):
            away = p - m
            on = np.abs(np.hypot(*away.T) - s) < 1.5
            arc = len(np.unique((np.arctan2(away[on, 1], away[on, 0]) * 36 / np.pi).astype(int))) / 72
            if best is None or arc > best[0]:
                best = (arc, m, s, p[on])
    if best is None or best[0] < (FIRST_ARC if near is None else MIN_ARC):
        return None
    # Sharpen the winner with every edge point that lies on it.
    p = best[3]
    fit = np.linalg.lstsq(np.c_[2 * p, np.ones(len(p))], (p**2).sum(1), rcond=None)[0]
    size = np.sqrt(fit[2] + fit[0] ** 2 + fit[1] ** 2)
    if not radius[0] * 0.95 < size < radius[1] * 1.05:
        fit, size = best[1], best[2]
    return np.array([fit[0] + x0, fit[1] + y0, size])


# ---------- the table in centimetres ----------


@dataclass
class Table:
    """One picture of the table, and how its pixels turn into centimetres."""

    image: np.ndarray
    to_cm: np.ndarray  # 3 x 3: pixels in `image` -> centimetres
    cards: np.ndarray  # n x 4 x 2, centimetres. Corner 0 of the first card is the origin
    note: np.ndarray  # centimetres
    error: float  # how far the card corners are from real cards, in centimetres


def _onto(shape: np.ndarray, points: np.ndarray) -> np.ndarray:
    """`shape` moved and turned, but not stretched, to lie on `points` as well as possible."""
    a, b = shape - shape.mean(0), points - points.mean(0)
    turn = np.arctan2(np.sum(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]), np.sum(a * b))
    c, s = np.cos(turn), np.sin(turn)
    return a @ np.array([[c, s], [-s, c]]) + points.mean(0)


def scale_from_cards(cards: list[np.ndarray]) -> tuple[np.ndarray, float]:
    """Pixels -> centimetres, from cards lying anywhere: afterwards each has to have the size of a real card."""
    first = cards[0]
    # Start from the upper left corner of the first card, so centimetres point the same way as the picture
    k = np.argmin(first.sum(1))
    first = np.roll(first, -k, 0)
    w, h = CARD_CM if k % 2 == 0 else CARD_CM[::-1]
    size = np.array([[0, 0], [w, 0], [w, h], [0, h]])
    pixels = np.concatenate([first, *cards[1:]])
    mid, spread = pixels.mean(0), pixels.std()
    shrink = np.array([[1 / spread, 0, -mid[0] / spread], [0, 1 / spread, -mid[1] / spread], [0, 0, 1]])
    norm = apply(shrink, pixels)
    start = cv2.getAffineTransform(norm[:3].astype(np.float32), size[:3].astype(np.float32)).ravel()

    def off(x):
        cm = np.c_[norm, np.ones(len(norm))] @ np.append(x, 1).reshape(3, 3).T
        cm = cm[:, :2] / cm[:, 2:]
        rest = [q - _onto(Rect, q) for q in cm[4:].reshape(-1, 4, 2)]
        return np.concatenate([cm[:4] - size, *rest]).ravel()

    x = least_squares(off, np.append(start, [0, 0]))
    return np.append(x, 1).reshape(3, 3) @ shrink, float(np.abs(off(x)).max())


def read_table(image: np.ndarray) -> Table:
    cards = sorted(find_cards(image), key=lambda q: q.mean(0).sum())  # upper left first
    if len(cards) < 3:
        raise DatasetError(
            f"Only {len(cards)} whole cards are visible. At least 3 of the 4 have to be fully in the picture."
        )
    to_cm, error = scale_from_cards(cards)
    if error > 0.5:
        raise DatasetError(
            "The four cards don't fit together. Use four equal playing cards and lay them flat."
        )
    note = find_note(image, np.concatenate(cards))
    if note is None:
        raise DatasetError("The yellow note between the cards was not found")
    return Table(image, to_cm, apply(to_cm, np.array(cards)), apply(to_cm, note), error)


def inner_corners(cards: np.ndarray) -> np.ndarray:
    """The corner of every card that points to the middle of the table."""
    middle = cards.reshape(-1, 2).mean(0)
    return np.array([card[np.argmin(np.linalg.norm(card - middle, axis=1))] for card in cards])


def area_of(cards: np.ndarray) -> np.ndarray:
    """[[left, top], [right, bottom]] of the space between the cards."""
    inner, middle = inner_corners(cards), cards.reshape(-1, 2).mean(0)
    left, right = inner[inner[:, 0] < middle[0]], inner[inner[:, 0] > middle[0]]
    top, bottom = inner[inner[:, 1] < middle[1]], inner[inner[:, 1] > middle[1]]
    if not all(len(side) for side in (left, right, top, bottom)):
        raise DatasetError("Put one card in every corner of the area")
    return np.array([[left[:, 0].max(), top[:, 1].max()], [right[:, 0].min(), bottom[:, 1].min()]])


# ---------- lining pictures up ----------


def _grey(image: np.ndarray) -> np.ndarray:
    return cv2.createCLAHE(3.0, (8, 8)).apply(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))


def same_table(image: np.ndarray, table: np.ndarray) -> np.ndarray:
    """Pixels in `image` -> pixels in `table`, two pictures of the same table taken from different places."""
    sift = cv2.SIFT_create(4000, contrastThreshold=0.015)
    (k1, d1), (k2, d2) = (sift.detectAndCompute(_grey(x), None) for x in (image, table))
    pairs = [m for m, n in cv2.BFMatcher().knnMatch(d1, d2, k=2) if m.distance < 0.75 * n.distance]
    a = np.float32([k1[m.queryIdx].pt for m in pairs])
    b = np.float32([k2[m.trainIdx].pt for m in pairs])
    h, ok = cv2.findHomography(a, b, cv2.USAC_MAGSAC, 2.0) if len(a) > 20 else (None, None)
    if h is None or ok.sum() < 40:
        raise DatasetError("This video doesn't seem to show the same table as the others")
    return h


class Steady:
    """Lines up every frame of a video with its first one, so a moving phone doesn't matter."""

    def __init__(self, first: np.ndarray):
        self.first = _grey(first)
        self.points = cv2.goodFeaturesToTrack(self.first, 900, 0.004, 9)
        self.h = np.eye(3)  # frame -> first frame

    def __call__(self, image: np.ndarray) -> np.ndarray:
        h, w = self.first.shape
        for _ in range(2):
            moved = cv2.warpPerspective(_grey(image), self.h, (w, h), borderMode=cv2.BORDER_REPLICATE)
            there, ok, _ = cv2.calcOpticalFlowPyrLK(
                self.first, moved, self.points, None, winSize=(21, 21), maxLevel=3
            )
            back, ok2, _ = cv2.calcOpticalFlowPyrLK(
                moved, self.first, there, None, winSize=(21, 21), maxLevel=3
            )
            good = (ok & ok2).ravel().astype(bool) & (
                np.linalg.norm(back - self.points, axis=2).ravel() < 0.7
            )
            fix, inside = cv2.findHomography(there[good], self.points[good], cv2.USAC_MAGSAC, 1.5)
            if fix is None or inside.sum() < 40:
                raise DatasetError("The phone moved too much to follow the table")
            self.h = fix @ self.h
        return self.h


# ---------- the hand ----------


class HandColour:
    """Tells this person's hand from this table by colour, learned from the video itself.

    The hand detector finds most hands, but not one that is half outside the picture. Its colour is still there.
    """

    def __init__(self, hand: np.ndarray, table: np.ndarray):
        def share(pixels):
            hist = np.histogramdd(pixels, (16, 64, 64), [[0, 256]] * 3)[0]
            hist = np.stack([cv2.GaussianBlur(layer, (0, 0), 1) for layer in hist])
            hist = hist + 0.5 * (
                np.roll(hist, 1, 0) + np.roll(hist, -1, 0)
            )  # a little brighter or darker is fine
            return hist / hist.sum()

        self.lookup = share(hand) > 2 * share(table) + 1e-5

    def __call__(self, image: np.ndarray) -> np.ndarray:
        lab = cv2.cvtColor(cv2.GaussianBlur(image, (5, 5), 0), cv2.COLOR_BGR2LAB)
        mask = self.lookup[lab[..., 0] >> 4, lab[..., 1] >> 2, lab[..., 2] >> 2]
        return cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))


def _hand_pixels(image: np.ndarray, detect) -> np.ndarray:
    """Colours along the bones of every hand found."""
    from datalab.hands3d import BONES

    lab = cv2.cvtColor(cv2.GaussianBlur(image, (5, 5), 0), cv2.COLOR_BGR2LAB)
    mask = np.zeros(image.shape[:2], np.uint8)
    for points in detect(image):
        for a, b in BONES:
            cv2.line(mask, tuple(int(v) for v in points[a]), tuple(int(v) for v in points[b]), 1, 3)
    return lab[mask > 0]


def touching(mask: np.ndarray, x: float, y: float, r: float, per_cm: float) -> np.ndarray | None:
    """The point on the object's edge where the hand pushes, in pixels."""
    close, far = (r + limit * per_cm for limit in TOUCH_CM)
    size, (h, w) = int(far + 2), mask.shape
    ys, xs = np.mgrid[
        max(0, int(y) - size) : min(h, int(y) + size), max(0, int(x) - size) : min(w, int(x) + size)
    ]
    away = np.hypot(xs - x, ys - y)
    on = (mask[ys, xs] > 0) & (away > close) & (away < far)
    if on.sum() < 0.35 * per_cm**2:  # less than about a third of a square centimetre
        return None
    turn = np.arctan2(ys[on] - y, xs[on] - x)
    turn = np.arctan2(np.sin(turn).mean(), np.cos(turn).mean())
    return np.array([x + r * np.cos(turn), y + r * np.sin(turn)])


# ---------- whole videos ----------


@dataclass
class Track:
    """One push. Distances in centimetres, NaN where nothing was found."""

    fps: float
    object: np.ndarray  # n x 2, middle of the object
    push: np.ndarray  # n x 2, where the hand touches its edge
    note: np.ndarray
    radius: float  # of the object

    @property
    def left(self) -> np.ndarray:
        return np.linalg.norm(self.object - self.note, axis=1)

    def to_json(self) -> dict:
        def points(a):
            return [None if np.isnan(p).any() else [round(float(v), 2) for v in p] for p in a]

        left = self.left[~np.isnan(self.left)]
        moving = np.linalg.norm(self.object[5:] - self.object[:-5], axis=1) * self.fps / 5 > 1.5
        return {
            "fps": self.fps, "object": points(self.object), "push": points(self.push),
            "note": [round(float(v), 2) for v in self.note], "radius": round(self.radius, 2),
            "start_cm": round(float(np.median(left[:10])), 1), "end_cm": round(float(np.median(left[-10:])), 1),
            "object_found": round(float(np.mean(~np.isnan(self.left))), 3),
            "push_found": round(float(np.mean(~np.isnan(self.push[5:][moving, 0]))) if moving.any() else 0.0, 3),
        }  # fmt: skip

    @staticmethod
    def from_json(d: dict) -> "Track":
        def points(rows):
            return np.array([[np.nan, np.nan] if p is None else p for p in rows], float)

        return Track(
            d["fps"], points(d["object"]), points(d["push"]), np.array(d["note"], float), d["radius"]
        )


def _smooth(points: np.ndarray, width: int = 5) -> np.ndarray:
    """Median over a few frames. Frames without a point stay empty unless both neighbours have one."""
    half, out = width // 2, np.full_like(points, np.nan)
    for i in range(len(points)):
        near = points[max(0, i - half) : i + half + 1]
        near = near[~np.isnan(near[:, 0])]
        if len(near) > half:
            out[i] = np.median(near, 0)
    return out


def follow(path: Path, table: Table, hand: HandColour, checked: Path | None = None) -> Track:
    """Follows object and hand through one video. Writes a copy with the result drawn on it to `checked`."""
    steady = base = last = writer = None
    objects, pushes, sizes, fps = [], [], [], probe(path)["fps"]
    trail = []
    try:
        for image in frames(path):
            if steady is None:
                steady, base = Steady(image), table.to_cm @ same_table(image, table.image)
                note = find_note(image, apply(np.linalg.inv(base), table.cards.reshape(-1, 2)))
                note = table.note if note is None else apply(base, note)
            to_cm = base @ steady(image)
            middle = np.array(image.shape[1::-1]) / 2
            per_cm = 1 / np.linalg.norm(np.diff(apply(to_cm, [middle, middle + (1, 0)]), axis=0))
            if last is None:
                seen = find_object(image, (OBJECT_CM[0] * per_cm, OBJECT_CM[1] * per_cm))
            else:
                seen = find_object(image, (last[2] * 0.9, last[2] * 1.1), near=last)
            touch = None
            if seen is not None:
                last = seen
                edge = seen[:2] + np.array([[seen[2], 0], [-seen[2], 0], [0, seen[2]], [0, -seen[2]]])
                sizes.append(np.linalg.norm(apply(to_cm, edge) - apply(to_cm, seen[:2]), axis=1).mean())
                touch = touching(hand(image), *seen, per_cm)
            objects.append([np.nan] * 2 if seen is None else apply(to_cm, seen[:2]))
            pushes.append([np.nan] * 2 if touch is None else apply(to_cm, touch))
            if checked:
                trail.append(objects[-1])
                writer = writer or _writer(checked, image.shape, fps)
                writer.stdin.write(_draw(image, np.linalg.inv(to_cm), trail, seen, touch, note).tobytes())
    finally:
        if writer:
            writer.stdin.close()
            writer.wait()
    if len(sizes) < 10:
        raise DatasetError("No white round object was found in this video")
    return Track(fps, _smooth(np.array(objects)), _smooth(np.array(pushes)), note, float(np.median(sizes)))


def _writer(out: Path, shape, fps: float) -> subprocess.Popen:
    size = f"{shape[1]}x{shape[0]}"
    return subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", size, "-r", f"{fps}", "-i", "-"]
        + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p"]
        + ["-vf", "crop=trunc(iw/2)*2:trunc(ih/2)*2", "-movflags", "+faststart", str(out)],
        stdin=subprocess.PIPE,
    )  # fmt: skip


def _draw(image, to_px, trail, seen, touch, note) -> np.ndarray:
    blue, pink, red = (255, 120, 0), (180, 0, 200), (40, 40, 235)
    out = image.copy()
    path = np.array([p for p in trail if not np.isnan(p[0])])
    if len(path):
        cv2.polylines(out, [apply(to_px, path).astype(np.int32)], False, blue, 3, cv2.LINE_AA)
    if seen is not None:
        cv2.circle(out, (int(seen[0]), int(seen[1])), int(seen[2]), blue, 3, cv2.LINE_AA)
    cv2.drawMarker(out, tuple(int(v) for v in apply(to_px, note)), red, cv2.MARKER_CROSS, 24, 3)
    if touch is not None:
        cv2.circle(out, (int(touch[0]), int(touch[1])), 8, pink, -1, cv2.LINE_AA)
    return out


def follow_all(
    videos: list[Path], out: list[Path], progress=lambda done, total, message: None
) -> tuple[Table, list[Track]]:
    """All videos of one table. The one with the most cards in its first picture sets the scale for all."""
    from datalab.push.hand import find_hands

    total = len(videos) + 1
    progress(0, total, "Finding cards, note and hands")
    firsts = [next(frames(v)) for v in videos]
    table = read_table(max(firsts, key=lambda image: len(find_cards(image))))
    pixels = []
    with find_hands() as detect:
        for video in videos:
            for i, image in enumerate(frames(video)):
                if i % 15 == 0:
                    pixels.append(_hand_pixels(image, detect))
    hand = np.concatenate(pixels)
    if len(hand) < 500:
        raise DatasetError("No hand was found in these videos")
    background = np.concatenate([cv2.cvtColor(f, cv2.COLOR_BGR2LAB)[::3, ::3].reshape(-1, 3) for f in firsts])
    colour, tracks = HandColour(hand, background), []
    for i, (video, checked) in enumerate(zip(videos, out, strict=True), 1):
        progress(i, total, f"Following the push in video {i}")
        try:
            tracks.append(follow(video, table, colour, checked))
        except DatasetError as exc:
            raise DatasetError(f"Video {i}: {exc}") from exc
    return table, tracks
