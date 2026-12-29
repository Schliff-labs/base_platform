"""Drawn videos in, pushing arm out. MediaPipe is replaced: it doesn't recognise a drawn hand."""

import json
import time
from contextlib import contextmanager
from pathlib import Path

import cv2
import numpy as np
import push_world as w
import pytest

from datalab.core.lerobot_io import DatasetError
from datalab.push import learn, robot, track
from datalab.push.arm import learn_arm
from datalab.push.track import Track, read_table

STARTS = [(9.0, 27.0), (25.0, 28.0), (9.0, 14.0)]


@contextmanager
def drawn_hands():
    def detect(image):
        ys, xs = np.nonzero(np.abs(image.astype(int) - w.SKIN).max(2) < 12)
        return (
            [] if len(xs) < 200 else [np.tile([xs.mean(), ys.mean()], (21, 1)) + np.arange(21)[:, None] * 0.3]
        )

    yield detect


@pytest.fixture(scope="module")
def videos(tmp_path_factory):
    out = tmp_path_factory.mktemp("videos")
    paths = [out / f"push_{i}.mp4" for i in range(len(STARTS))]
    return paths, [
        w.record_push(p, s, bend=0.5 * (i - 1), seed=i, seconds=5)
        for i, (p, s) in enumerate(zip(paths, STARTS))
    ]


@pytest.fixture(scope="module")
def tracks(videos, tmp_path_factory):
    out = tmp_path_factory.mktemp("checked")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("datalab.push.hand.find_hands", drawn_hands)
        return track.follow_all(videos[0], [out / f"{i}.mp4" for i in range(len(STARTS))])


@pytest.fixture(scope="module")
def policy(tracks):
    return learn.train(tracks[1], steps=1500, batch=256, seed=0, device="cpu")


def test_cards_give_the_scale_from_a_tilted_moving_phone():
    for shift, turn in (((0, 0), 0), ((25, -30), 4), ((-20, 12), -5)):
        table = read_table(w.draw(w.table_to_picture(shift, turn), thing=(10, 25)))
        assert len(table.cards) == 4 and table.error < 0.15
        first, *others = table.cards.mean(1)
        assert min(np.linalg.norm(o - first) for o in others) == pytest.approx(np.hypot(28, 0.3), abs=0.45)
        assert np.linalg.norm(table.note - table.cards[0].mean(0)) == pytest.approx(
            np.hypot(22 - 2.95, 12 - 4.55), abs=0.4
        )


def test_a_card_missing_is_said_plainly():
    image = w.draw(w.table_to_picture())
    image[500:, :] = w.WOOD
    with pytest.raises(DatasetError, match="Only 2 whole cards"):
        read_table(image)


def test_tracks_match_the_truth(videos, tracks):
    for true, t in zip(videos[1], tracks[1], strict=True):
        assert len(t.object) == len(true)
        off = np.linalg.norm((t.object - t.note) - (true - w.NOTE), axis=1)
        assert np.nanmax(off) < 0.5
        d = t.to_json()
        assert d["object_found"] == 1 and d["push_found"] > 0.95 and d["end_cm"] < 1
        assert (
            np.isnan(t.push[:10]).all() and np.isnan(t.push[-10:]).all()
        )  # no hand there, so no touch either
        assert np.nanmax(np.abs(Track.from_json(d).object - t.object)) < 0.01


def test_nothing_is_found_on_a_table_without_object():
    empty = w.draw(w.table_to_picture())
    assert track.find_object(empty, (30, 60)) is None
    assert track.find_note(empty, np.array([[0, 0], [100, 0], [100, 100], [0, 100]], float)) is None


def test_the_policy_learns_to_steer(tracks, policy, tmp_path):
    table, _ = tracks
    result = learn.report(policy, table.note, track.area_of(table.cards))
    assert result["on_note"] > 180 and result["untrained_on_note"] < 20
    policy.save(tmp_path / "p.pt")
    again = learn.Policy.load(tmp_path / "p.pt")
    where = np.array([10.0, 20.0]), np.array([7.0, 22.0]), table.note
    assert np.allclose(policy(*where), again(*where)) and again.radius == policy.radius


def test_wrong_way_moments_are_left_out():
    way = np.c_[np.linspace(20, 1, 31), np.zeros(31)]
    good = Track(30, way, way + [3.5, 0], np.zeros(2), 3.5)
    bad = Track(30, way[::-1], way[::-1] - [3.5, 0], np.zeros(2), 3.5)
    assert len(learn.examples([good])[0]) == 28 and learn.examples([good])[2] == 0
    assert len(learn.examples([bad])[0]) == 0 and learn.examples([bad])[2] == 28


def test_the_arm_is_learned_from_five_touches():
    true = w.PretendArm((0, 0)).true
    points = np.array([[6, 9], [28, 9], [6, 31], [28, 31], [22, 12]], float)
    touched = np.array([true.reach(*p, 0) for p in points]) + np.random.default_rng(0).normal(0, 0.2, (5, 4))
    arm, off = learn_arm(touched, points)
    assert off.max() < 0.4
    for spot in ([8, 12, 1.5], [26, 28, 1.5], [17, 20, 9]):
        assert np.linalg.norm(true.finger(arm.reach(*spot)) - spot) < 0.6
        assert np.allclose(arm.finger(arm.reach(*spot)), spot, atol=1e-6)
    assert arm.reach(17, -60, 1.5) is None


def _pusher(arm: w.PretendArm, policy):
    table = read_table(w.draw(w.table_to_picture()))
    spots = iter(robot.places(table))
    shape = robot.set_up(arm, table, lambda _: arm.touch(*next(spots)), say=lambda _: None)
    arm.angles = np.append(arm.true.reach(17, 32, 14), 0.0)
    table, loaded, roll = robot.load_set_up(w.draw(w.table_to_picture()))
    assert loaded == shape
    return robot.Pusher(arm, arm.camera, shape, roll, table, policy, arm.clock, arm.sleep)


@pytest.mark.parametrize("start", [(10, 25), (25, 28), (9, 14), (17, 22), (20, 29)])
def test_the_arm_pushes_the_object_onto_the_note(policy, start):
    arm = w.PretendArm(start)
    left = _pusher(arm, policy).push(say=lambda _: None)
    assert left < 1.5 and np.linalg.norm(arm.thing - w.NOTE) < 1.5
    assert arm.lowest > 0.5  # never into the table
    assert arm.true.finger(arm.angles)[2] > 6  # and lifted at the end


def test_the_arm_stops_and_lifts_when_the_object_is_lost(policy):
    arm = w.PretendArm((10, 25))
    pusher = _pusher(arm, policy)
    send, seen = arm.send, []

    def hide(angles):
        send(angles)
        if arm.true.finger(arm.angles)[2] < 2:
            arm.hidden = True
            seen.append(arm.t)

    arm.send = hide
    with pytest.raises(DatasetError, match="lost the object"):
        pusher.push(say=lambda _: None)
    assert arm.t - seen[0] < robot.LOST_S + 5 and arm.true.finger(arm.angles)[2] > 6


def test_cards_and_phone_may_move_after_the_set_up(policy, monkeypatch):
    _pusher(w.PretendArm((10, 25)), policy)
    note = robot.load_set_up(w.draw(w.table_to_picture()))[0].note
    monkeypatch.setattr(w, "CARDS", [w.CARDS[0], (30.0, 1.8), *w.CARDS[2:]])
    moved = robot.load_set_up(w.draw(w.table_to_picture((12, -9), 2)))[0]
    assert np.linalg.norm(moved.note - note) < 0.3


def test_upload_track_train(client, wait, videos, monkeypatch):
    monkeypatch.setattr("datalab.push.hand.find_hands", drawn_hands)
    files = [("files", (p.name, p.read_bytes(), "video/mp4")) for p in videos[0]]
    ds = client.post("/api/datasets/upload", files=files, data={"name": "ring", "consent": "true"}).json()[
        "dataset_id"
    ]
    assert client.get(f"/api/datasets/{ds}/pushes").json() is None
    early = client.post("/api/train-runs", json={"dataset_id": ds, "steps": 300})
    assert early.status_code == 400 and "Find the paths" in early.json()["detail"]
    assert all(r["dataset_id"] != ds for r in client.get("/api/train-runs").json())

    job = wait(client.post(f"/api/datasets/{ds}/pushes"))
    assert job["status"] == "done", job["error"]
    data = client.get(f"/api/datasets/{ds}/pushes").json()
    assert [t["episode"] for t in data["tracks"]] == [0, 1, 2] and client.get(f"/api/datasets/{ds}").json()[
        "pushes"
    ]
    assert client.get(f"/api/datasets/{ds}/pushes/1/video").headers["content-type"] == "video/mp4"
    assert client.get(f"/api/datasets/{ds}/pushes/9/video").status_code == 404

    episode = client.get(f"/api/datasets/{ds}/episodes").json()[2]["id"]
    client.patch(f"/api/episodes/{episode}", json={"status": "rejected"})
    body = {"dataset_id": ds, "steps": 600, "batch_size": 256, "device": "cpu"}
    run = client.post("/api/train-runs", json=body).json()
    assert run["policy"] == "push"
    deadline = time.time() + 120
    while (r := client.get(f"/api/train-runs/{run['id']}").json())[
        "status"
    ] == "running" and time.time() < deadline:
        time.sleep(0.2)
    assert r["status"] == "done", r["error"]
    assert (
        len(r["curve"]) == 50 and r["virtual_test"]["trials"] == 200 and len(r["virtual_test"]["cards"]) == 4
    )
    assert f"push-robot {run['id']}" in r["rollout_command"]
    used = json.loads((Path(r["output_dir"]) / "pushes.json").read_text())
    assert [t["episode"] for t in used["tracks"]] == [0, 1]  # the rejected video wasn't learned from


def test_robot_recordings_cannot_be_tracked_as_pushes(client, imported):
    assert client.post(f"/api/datasets/{imported}/pushes").status_code == 409


def test_setup_picture_shows_the_points(tmp_path):
    table = read_table(w.draw(w.table_to_picture()))
    robot.picture(table, robot.places(table), tmp_path / "p.jpg")
    assert cv2.imread(str(tmp_path / "p.jpg")).shape == table.image.shape


def test_the_two_robot_commands_from_start_to_end(imported, policy, tmp_path, monkeypatch):
    """What a person types, with a pretend arm and camera in place of the real ones."""
    from typer.testing import CliRunner

    from datalab import cli, training
    from datalab.core.db import session
    from datalab.core.models import TrainRun

    arm = w.PretendArm((10, 25))
    arm.loose = arm.hold = arm.close = lambda: None
    eye = type("Eye", (), {"__call__": lambda _: arm.camera(), "close": lambda _: None})()
    monkeypatch.setattr(robot, "SO101", lambda port, name: arm)
    monkeypatch.setattr(robot, "Overhead", lambda number: eye)
    pusher = robot.Pusher
    monkeypatch.setattr(robot, "Pusher", lambda *a: pusher(*a, clock=arm.clock, sleep=arm.sleep))

    spots = iter(robot.places(read_table(w.draw(w.table_to_picture()))))

    def ready(text):
        if text.startswith("Fold"):
            arm.hidden, arm.sees_arm = True, False
        elif text.startswith("Point"):
            arm.touch(*next(spots))
        elif text.startswith("Hold the arm up"):
            arm.angles = np.append(arm.true.reach(17, 32, 14), 0.0)
        elif text.startswith("Push"):
            arm.hidden, arm.sees_arm = False, True

    monkeypatch.setattr(cli, "_ready", ready)
    done = CliRunner().invoke(cli.app, ["push-setup", "--port", "x"], catch_exceptions=False)
    assert done.exit_code == 0 and "at the points you touched" in done.output

    policy.save(tmp_path / "push_policy.pt")
    monkeypatch.setattr(training, "checkpoint", lambda run: str(tmp_path / "push_policy.pt"))
    with session() as db:
        run = TrainRun(dataset_id=imported, policy="push", steps=1, batch_size=1, device="cpu",
                       status="done", output_dir=str(tmp_path))  # fmt: skip
        db.add(run)
        db.commit()
        number = run.id
    done = CliRunner().invoke(cli.app, ["push-robot", str(number), "--port", "x"], catch_exceptions=False)
    assert done.exit_code == 0 and "1 of 1 on the note" in done.output, done.output
