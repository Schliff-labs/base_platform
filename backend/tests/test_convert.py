import hashlib
import shutil

import numpy as np
import pytest
from legacy import to_v21

from datalab.core.lerobot_io import LeRobotFolder
from datalab.demo import _all_frames

WRIST = "observation.images.wrist"


@pytest.fixture(scope="module")
def v21(tmp_path_factory, planted):
    out = tmp_path_factory.mktemp("legacy") / "v21"
    to_v21(planted[0], out, second_camera=WRIST)
    return out


def snapshot(root):
    return {p.relative_to(root): hashlib.md5(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}


def test_v21_is_converted_without_changing_the_data_or_the_original(client, wait, v21, planted):
    before = snapshot(v21)
    body = {"path": str(v21), "name": "legacy", "consent": True}
    job = wait(client.post("/api/datasets/import", json=body))
    assert job["status"] == "done", job["error"]
    assert snapshot(v21) == before
    assert [p.name for p in v21.parent.iterdir()] == ["v21"]  # no leftovers next to it

    ds = job["result"]["dataset_id"]
    d = client.get(f"/api/datasets/{ds}").json()
    assert d["converted_from"] == "v2.1" and len(d["cameras"]) == 2
    old, new = LeRobotFolder(planted[0]), LeRobotFolder(d["root"])
    front = old.cameras[0]
    assert len(new.episodes) == len(old.episodes)
    for i in old.episodes.index:
        a, b = old.signals(i), new.signals(i)
        assert a.names == b.names
        for x, y in ((a.t, b.t), (a.state, b.state), (a.action, b.action)):
            assert np.array_equal(x, y)
    for i in (0, 7, 15):
        expected = _all_frames(old.clip(i, front)).astype(int)
        for camera, frames in ((front, expected), (WRIST, expected[:, :, ::-1])):
            got = _all_frames(new.clip(i, camera))[: len(frames)].astype(int)
            assert got.shape == frames.shape and np.abs(got - frames).mean() < 2

    # The whole pipeline works on it, and finds the same defects.
    for stage in ("qa", "segment"):
        assert wait(client.post(f"/api/datasets/{ds}/run", json={"stage": stage}))["status"] == "done"
    for ep in client.get(f"/api/datasets/{ds}/episodes").json():
        defect = planted[1].get(ep["index"])
        assert (defect in ep["flags"]) if defect else ep["flags"] == [], (ep["index"], defect, ep["flags"])
    client.post(f"/api/datasets/{ds}/apply-suggestions")
    job = wait(client.post(f"/api/datasets/{ds}/export"))
    assert job["status"] == "done", job["error"]


@pytest.mark.parametrize("gone", [f"videos/chunk-000/{WRIST}/episode_000003.mp4", "meta/episodes_stats.jsonl"])
def test_an_incomplete_v21_dataset_is_refused_and_leaves_nothing_behind(client, wait, v21, tmp_path, gone):
    broken = tmp_path / "broken"
    shutil.copytree(v21, broken)
    (broken / gone).unlink()
    job = wait(client.post("/api/datasets/import", json={"path": str(broken), "name": "broken"}))
    assert job["status"] == "failed" and "incomplete" in job["error"]
    from datalab import config

    assert not (config.DATA_DIR / "raw/broken_v1").exists()
    assert "broken" not in {d["name"] for d in client.get("/api/datasets").json()}
