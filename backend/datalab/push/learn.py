"""Behavioural cloning: from "the object is here, the fingers are there" to "move the fingers this way".

Runs as its own process, started by training.py:  python -m datalab.push.learn <folder> --steps 3000
Reads pushes.json from the folder and writes push_policy.pt and result.json next to it.
"""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
from torch import nn

from datalab.push.track import SUCCESS_CM, Track

STEP_S = 0.1  # one decision every tenth of a second
STOP_CM = 1.0  # close enough: stop pushing
FASTEST_CM = 1.5  # per decision
WRONG_WAY = 45  # degrees. Moments when the object left its way to the note by more are not taught
STAY_BEHIND = 1.0  # see Policy
TRIALS = 200


def turn(v: np.ndarray, angle) -> np.ndarray:
    c, s = np.cos(angle), np.sin(angle)
    return np.stack([c * v[..., 0] - s * v[..., 1], s * v[..., 0] + c * v[..., 1]], -1)


def look(thing: np.ndarray, push: np.ndarray, note: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """What the policy sees, turned so that the note is always straight ahead, and the angle it was turned by.

    The object is round and the table is flat, so a push to the left and a push upwards are the same problem.
    """
    way = note - thing
    angle = np.arctan2(way[..., 1], way[..., 0])
    return np.concatenate(
        [np.linalg.norm(way, axis=-1, keepdims=True) / 20, turn(push - thing, -angle) / 4], -1
    ), angle


def examples(tracks: list[Track]) -> tuple[np.ndarray, np.ndarray, int]:
    """(what was seen, how the fingers moved next) for every moment the object was being pushed."""
    seen, moves, wrong = [], [], 0
    for t in tracks:
        ahead = max(1, round(STEP_S * t.fps))
        for i in range(len(t.object) - ahead):
            move, went = t.push[i + ahead] - t.push[i], t.object[i + ahead] - t.object[i]
            if np.isnan(move).any() or np.isnan(went).any() or np.linalg.norm(went) < 0.05:
                continue
            x, angle = look(t.object[i], t.push[i], t.note)
            off = turn(went, -angle)
            if abs(np.degrees(np.arctan2(off[1], off[0]))) > WRONG_WAY:
                wrong += 1
                continue
            seen.append(x)
            moves.append(turn(move, -angle) / (ahead / t.fps) * STEP_S)
    return np.array(seen), np.array(moves), wrong


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(3, 64), nn.Tanh(), nn.Linear(64, 64), nn.Tanh(), nn.Linear(64, 2)
        )
        self.register_buffer("mean", torch.zeros(3))
        self.register_buffer("std", torch.ones(3))

    def forward(self, x):
        return self.layers((x - self.mean) / self.std)


@dataclass
class Policy:
    """The learned push, plus one fixed rule.

    A person pushes with several fingers, and they hold the object. A robot pushes with one, and the object slips off
    to the side. So the finger is also moved around the edge, back to behind the object, by STAY_BEHIND for every
    radian it is off. This rule is written by hand. Direction and speed of the push come from the videos.
    """

    net: Net
    radius: float  # of the object it was trained on, in centimetres

    def __call__(self, thing: np.ndarray, push: np.ndarray, note: np.ndarray) -> np.ndarray:
        """How far to move the fingers in the next STEP_S, in centimetres. Works on one push or on many at once."""
        x, angle = look(thing, push, note)
        with torch.no_grad():
            move = self.net(torch.tensor(x, dtype=torch.float32)).numpy().astype(float)
        off = np.arctan2(x[..., 2], -x[..., 1])  # 0 when the finger is exactly behind the object
        back = np.stack([-np.sin(off), -np.cos(off)], -1)  # along the edge, towards there
        move = move + back * (STAY_BEHIND * off * np.linalg.norm(move, axis=-1))[..., None]
        move = turn(move, angle)
        speed = np.linalg.norm(move, axis=-1, keepdims=True)
        return move * np.minimum(1, FASTEST_CM / np.maximum(speed, 1e-9))

    def save(self, path: Path) -> None:
        torch.save({"net": self.net.state_dict(), "radius": self.radius}, path)

    @staticmethod
    def load(path: Path) -> "Policy":
        saved = torch.load(path, map_location="cpu", weights_only=True)
        net = Net()
        net.load_state_dict(saved["net"])
        return Policy(net.eval(), float(saved["radius"]))


def train(
    tracks: list[Track], steps: int, batch: int, seed: int, device: str, log=lambda step, loss: None
) -> Policy:
    torch.manual_seed(seed)
    seen, moves, _ = examples(tracks)
    if len(seen) < 50:
        raise SystemExit("Too few moments where the object is being pushed. Record more pushes.")
    # A mirrored push is a correct push too, so every example counts twice.
    seen, moves = np.concatenate([seen, seen * [1, 1, -1]]), np.concatenate([moves, moves * [1, -1]])
    x, y = (torch.tensor(a, dtype=torch.float32, device=device) for a in (seen, moves))
    net = Net().to(device)
    net.mean.copy_(x.mean(0))
    net.std.copy_(x.std(0))
    adam = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-3)
    slower = torch.optim.lr_scheduler.CosineAnnealingLR(adam, steps)
    for step in range(1, steps + 1):
        pick = torch.randint(len(x), (batch,), device=device)
        noisy = x[pick] + 0.03 * torch.randn(batch, 3, device=device)  # a camera is never exact
        loss = nn.functional.smooth_l1_loss(net(noisy), y[pick])
        adam.zero_grad()
        loss.backward()
        adam.step()
        slower.step()
        log(step, loss)
    return Policy(net.to("cpu").eval(), float(np.median([t.radius for t in tracks])))


def virtual_test(
    choose, note: np.ndarray, radius: float, area: np.ndarray, trials: int = TRIALS, seed: int = 1
):
    """Pushes a virtual object from new places. Returns its path in every trial, decisions x trials x 2.

    Much easier than a real table: the finger is a point, the object slides without turning or sticking, and the
    finger starts behind it. Passing shows that the policy learned to steer. Only the robot shows whether it works.
    """
    rng = np.random.default_rng(seed)
    low, high = area + radius * np.array([[1], [-1]])
    thing = np.empty((0, 2))
    while len(thing) < trials:
        spots = rng.uniform(low, high, (trials * 4, 2))
        thing = np.concatenate([thing, spots[np.linalg.norm(spots - note, axis=1) > 2 * radius]])[:trials]
    away = thing - note
    start = np.arctan2(away[:, 1], away[:, 0]) + np.radians(rng.uniform(-20, 20, trials))
    push = thing + radius * np.stack([np.cos(start), np.sin(start)], 1)
    path, parts = [thing], 10
    for _ in range(round(15 / STEP_S)):
        move = choose(thing + rng.normal(0, 0.2, thing.shape), push)  # seen with an error of about 2 mm
        move = np.where(np.linalg.norm(thing - note, axis=1, keepdims=True) < STOP_CM, 0, move)
        for _ in range(parts):
            push = push + move / parts
            gap = thing - push
            far = np.linalg.norm(gap, axis=1, keepdims=True)
            thing = thing + gap / np.maximum(far, 1e-9) * np.maximum(radius - far, 0)
        path.append(thing)
    return np.array(path)


def report(policy: Policy, note: np.ndarray, area: np.ndarray) -> dict:
    def run(p):
        path = virtual_test(lambda thing, push: p(thing, push, note), note, p.radius, area)
        return path, np.linalg.norm(path[-1] - note, axis=1)

    path, left = run(policy)
    # The same network and the same fixed rule before any training: what the videos added.
    torch.manual_seed(0)
    _, untrained = run(Policy(Net().eval(), policy.radius))
    return {
        "trials": TRIALS,
        "on_note": int((left < SUCCESS_CM).sum()),
        "untrained_on_note": int((untrained < SUCCESS_CM).sum()),
        "median_cm": round(float(np.median(left)), 1),
        "note": note.round(2).tolist(),
        "radius": policy.radius,
        "paths": [
            {"on_note": bool(left[i] < SUCCESS_CM), "points": path[::3, i].round(1).tolist()}
            for i in range(40)
        ],
    }


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("folder", type=Path)
    args.add_argument("--steps", type=int, default=3000)
    args.add_argument("--batch", type=int, default=256)
    args.add_argument("--seed", type=int, default=1000)
    args.add_argument("--device", default="cpu")
    args.add_argument("--log-every", type=int, default=60)
    a = args.parse_args()

    data = json.loads((a.folder / "pushes.json").read_text())
    tracks = [Track.from_json(t) for t in data["tracks"]]
    seen, _, wrong = examples(tracks)
    print(
        f"{len(tracks)} pushes, {len(seen)} examples, {wrong} moments of pushing the wrong way left out",
        flush=True,
    )

    recent = []

    def log(step, loss):
        recent.append(loss.detach())
        if step % a.log_every == 0:
            print(f"step:{step} loss:{torch.stack(recent).mean().item():.5f}", flush=True)
            recent.clear()

    policy = train(tracks, a.steps, a.batch, a.seed, a.device, log)
    policy.save(a.folder / "push_policy.pt")
    result = report(policy, np.median([t.note for t in tracks], 0), np.array(data["area"]))
    result["cards"] = data["cards"]
    (a.folder / "result.json").write_text(json.dumps(result))
    print(f"Virtual test: {result['on_note']} of {result['trials']} on the note", flush=True)


if __name__ == "__main__":
    main()
