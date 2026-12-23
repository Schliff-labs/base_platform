import subprocess
from pathlib import Path

import pytest

from datalab import stats
from datalab.core.models import Dataset, TrainRun
from datalab.training import command, log_path, loss_curve


def test_video_supports_seeking_and_rejects_unknown_cameras(client, imported):
    ep = client.get(f"/api/datasets/{imported}/episodes").json()[0]["id"]
    r = client.get(f"/api/episodes/{ep}/video/observation.images.front", headers={"Range": "bytes=0-99"})
    assert r.status_code == 206 and len(r.content) == 100
    assert client.get(f"/api/episodes/{ep}/video/nope").status_code == 404


def test_bad_import_reports_why(client, wait, tmp_path):
    job = wait(client.post("/api/datasets/import", json={"path": str(tmp_path), "name": "x"}))
    assert job["status"] == "failed" and "info.json" in job["error"]


def test_upload_and_check_egocentric_video(client, wait, tmp_path):
    video = tmp_path / "work.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=2:size=320x240:rate=30", str(video)], check=True
    )
    files = [("files", ("../../work.mp4", video.read_bytes(), "video/mp4"))]
    r = client.post("/api/datasets/upload", files=files, data={"name": "ego", "consent": "true"})
    assert r.status_code == 201, r.text
    ds = client.get(f"/api/datasets/{r.json()['dataset_id']}").json()
    assert ds["source"] == "egocentric" and ds["episodes"] == 1
    broken = client.post("/api/datasets/upload", files=[("files", ("a.mp4", b"not a video"))], data={"name": "bad"})
    assert broken.status_code == 400 and "a.mp4" in broken.json()["detail"]
    job = wait(client.post(f"/api/datasets/{ds['id']}/export"))
    assert job["status"] == "failed" and "no robot actions" in job["error"]


@pytest.mark.parametrize("suffix", ["mov", "mp4", "mkv"])
def test_upload_removes_sound_and_location(client, tmp_path, suffix):
    video = tmp_path / f"phone.{suffix}"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=2:size=320x240:rate=30"]
        + ["-f", "lavfi", "-i", "sine=duration=2", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac"]
        + ["-metadata", "location=+48.1371+011.5754/", "-metadata", "comment=private", "-metadata", "make=Phone"]
        + ["-metadata:s:v:0", "title=private", "-movflags", "use_metadata_tags", str(video)],
        check=True,
    )
    assert b"+48.1371" in video.read_bytes()
    r = client.post(
        "/api/datasets/upload",
        files=[("files", (video.name, video.read_bytes(), "video/mp4"))],
        data={"name": f"private_{suffix}", "consent": "true"},
    )
    assert r.status_code == 201, r.text
    (stored,) = Path(client.get(f"/api/datasets/{r.json()['dataset_id']}").json()["root"]).iterdir()
    kept = stored.read_bytes()
    assert not any(secret in kept for secret in (b"+48.1371", b"private", b"Phone"))
    assert _streams(stored) == ["video"]
    assert _frames(stored) == _frames(video)  # the picture is untouched


def _streams(path):
    cmd = ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.split()


def _frames(path):
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-f", "framemd5", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    return [line.split(",")[-1].strip() for line in out.splitlines() if not line.startswith("#")]


def test_a_video_that_cannot_be_cleaned_is_not_stored(client, tmp_path, monkeypatch):
    video = tmp_path / "a.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=1", str(video)], check=True)
    monkeypatch.setattr("datalab.core.video.HARMLESS_TAGS", set())
    r = client.post("/api/datasets/upload", files=[("files", ("a.mp4", video.read_bytes()))], data={"name": "unclean"})
    assert r.status_code == 400 and "was not stored" in r.json()["detail"]
    assert "unclean" not in {d["name"] for d in client.get("/api/datasets").json()}


def test_receipt_only_compares_equal_training(client, wait, imported):
    client.post(f"/api/datasets/{imported}/apply-suggestions")
    v2 = wait(client.post(f"/api/datasets/{imported}/export"))["result"]["dataset_id"]
    name = client.get(f"/api/datasets/{v2}").json()["name"]

    def add(ds, successes, steps):
        body = {"dataset_id": ds, "trials": 20, "successes": successes, "train_steps": steps}
        assert client.post("/api/evals", json=body).status_code == 201

    def receipt():
        return next(r for r in client.get("/api/receipts").json() if r["name"] == name)

    add(imported, 8, 50_000)
    add(v2, 14, 30_000)
    assert receipt()["comparisons"] == []
    add(v2, 14, 50_000)
    (c,) = receipt()["comparisons"]
    assert c["diff"] == pytest.approx(0.3) and c["low"] < 0.3 < c["high"]
    bad = {"dataset_id": v2, "trials": 5, "successes": 6, "train_steps": 1}
    assert client.post("/api/evals", json=bad).status_code == 422


def test_statistics_match_reference_values():
    # Reference: R prop.test/binom.wilson and fisher.test.
    assert stats.wilson(10, 20) == pytest.approx((0.2993, 0.7007), abs=1e-3)
    assert stats.fisher_p(8, 20, 14, 20) == pytest.approx(0.1110, abs=1e-3)
    assert stats.fisher_p(1, 20, 15, 20) < 0.001
    assert stats.wilson(0, 20)[0] == 0


def test_loss_curve_reads_lerobot_log_lines(client):
    run = TrainRun(id=999, dataset_id=1, steps=2000, log_freq=500)
    log_path(999).write_text(
        "INFO 2026 ot_train.py:1 step:500 smpl:4K ep:9 epch:0.1 loss:6.512 grdn:1.0\n"
        "noise\nINFO 2026 ot_train.py:1 step:1K smpl:8K ep:9 epch:0.2 loss:3.250 grdn:1.0\n"
    )
    assert loss_curve(run) == [{"step": 500, "loss": 6.512}, {"step": 1000, "loss": 3.25}]


def test_foreign_hostnames_are_refused(client):
    assert client.get("/api/datasets", headers={"Host": "evil.example"}).status_code == 400


def test_training_never_uploads():
    args = command(TrainRun(dataset_id=1, steps=10), Dataset(name="x", root="/tmp/x_v1"))
    assert {"--policy.push_to_hub=false", "--trackio.enable=false"} <= set(args)


def test_dataset_page_data(client, imported):
    d = client.get(f"/api/datasets/{imported}").json()
    assert [m["title"] for m in d["modules"]] == ["Ingest", "QA video", "QA motion", "Segment"]
    assert all(m["done"] for m in d["modules"])
    rows = client.get(f"/api/datasets/{imported}/episodes").json()
    idle = next(r for r in rows if "idle" in r["flags"])
    assert idle["flag_text"]["idle"].startswith("idle ")
    # Scores and flags agree: below 0.5 exactly when something is flagged.
    assert all((r["score"] < 0.5) == bool(r["flags"]) for r in rows)
    client.patch(f"/api/episodes/{rows[0]['id']}", json={"status": "kept"})
    left = client.get("/api/episodes", params={"status": "new", "dataset_id": imported}).json()
    assert len(left) == len(rows) - 1
    checks = [c for q in client.get(f"/api/episodes/{rows[0]['id']}").json()["qa"] for c in q["details"]["checks"]]
    assert {"Sharpness", "Brightness", "Motion smoothness", "Gripper closed on object"} <= {c["name"] for c in checks}
