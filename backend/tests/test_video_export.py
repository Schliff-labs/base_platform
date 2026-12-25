"""First-person video: what has to be true before it can leave the platform, and what a buyer gets."""

import json
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from datalab.core.lerobot_io import file_sha256


@pytest.fixture
def videos(client, tmp_path, request):
    """Three uploaded videos of 2, 3 and 4 seconds, with consent, not yet reviewed."""
    files = []
    for i, seconds in enumerate((2, 3, 4)):
        path = tmp_path / f"{i}.mp4"
        source = f"testsrc=duration={seconds}:size=320x240:rate=30"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, str(path)], check=True)
        files.append(("files", (path.name, path.read_bytes(), "video/mp4")))
    r = client.post(
        "/api/datasets/upload",
        files=files,
        data={"name": request.node.name, "consent": "true", "task": "Wire a plug"},
    )
    assert r.status_code == 201, r.text
    ds = r.json()["dataset_id"]
    return ds, [e["id"] for e in client.get(f"/api/datasets/{ds}/episodes").json()]


def _review(client, ids, *statuses):
    for i, status in zip(ids, statuses, strict=True):
        assert client.patch(f"/api/episodes/{i}", json={"status": status}).status_code == 200


def _export(client, wait, ds, **body):
    return wait(client.post(f"/api/datasets/{ds}/export", json=body))


def test_export_gives_a_buyer_everything(client, wait, videos):
    ds, ids = videos
    _review(client, ids, "kept", "rejected", "kept")
    steps = [{"t_start": 0, "t_end": 1, "label": "reach"}, {"t_start": 1, "t_end": 2, "label": "grasp"}]
    assert client.put(f"/api/episodes/{ids[2]}/segments", json=steps).status_code == 200
    job = _export(client, wait, ds, no_faces=True)
    assert job["status"] == "done", job["error"]

    out = client.get(f"/api/datasets/{job['result']['dataset_id']}").json()
    assert (out["kind"], out["source"], out["version"], out["episodes"]) == ("curated", "egocentric", 2, 2)
    root = Path(out["root"])
    table = pd.read_parquet(root / "episodes.parquet")
    assert list(table["duration_s"].round()) == [2, 4] and list(table["steps"]) == [0, 2]
    assert all(file_sha256(root / r.file) == r.sha256 for r in table.itertuples())
    assert list(pd.read_parquet(root / "meta/datalab/segments.parquet")["episode_index"]) == [1, 1]
    manifest = json.loads((root / "meta/datalab/manifest.json").read_text())
    assert [d["parent_index"] for d in manifest["dropped"]] == [1] and "found none" in manifest["faces"]

    card = (root / "README.md").read_text()
    assert "67% (0.1 of 0.1 min)" in card and "2, in 1 of 2 videos" in card
    assert "Frames with a hand in view | not measured" in card, (
        "a check that didn't run must not look like a result"
    )
    assert "version not recorded" in card

    # The exported copy opens in the platform like any other version.
    copy = client.get(f"/api/datasets/{out['id']}/episodes").json()[1]["id"]
    assert len(client.get(f"/api/episodes/{copy}").json()["segments"]) == 2
    assert client.get(f"/api/episodes/{copy}/video/video").status_code == 200


def test_export_needs_a_person_to_have_watched_every_video(client, wait, videos):
    ds, _ = videos
    wait(client.post(f"/api/datasets/{ds}/run", json={"module": "ingest_meta"}))
    assert client.post(f"/api/datasets/{ds}/apply-suggestions").json()["kept"] == 3
    job = _export(client, wait, ds, no_faces=True)
    assert job["status"] == "failed" and "Nobody has watched episode 0, 1, 2" in job["error"]


def test_export_needs_the_face_confirmation(client, wait, videos):
    ds, ids = videos
    _review(client, ids, "kept", "kept", "kept")
    job = _export(client, wait, ds)
    assert job["status"] == "failed" and "recognisable face" in job["error"]
    assert [v["version"] for v in client.get(f"/api/datasets/{ds}").json()["versions"]] == [1]


def test_export_leaves_out_videos_without_consent(client, wait, videos):
    ds, ids = videos
    _review(client, ids, "kept", "kept", "kept")
    client.patch(f"/api/episodes/{ids[0]}", json={"consent": False})
    job = _export(client, wait, ds, no_faces=True)
    assert job["status"] == "done" and job["result"]["episodes"] == 2
