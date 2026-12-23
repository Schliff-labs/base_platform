import json
import sqlite3
from pathlib import Path

import pytest

from datalab.core import db as database
from datalab.core.db import session
from datalab.core.models import Dataset, TrainRun


def rows(client, ds):
    return client.get(f"/api/datasets/{ds}/episodes").json()


def only(client, ds):
    """Leaves every other dataset out of the metrics."""
    for d in client.get("/api/datasets").json():
        if d["kind"] == "raw":
            client.patch(f"/api/datasets/{d['id']}", json={"in_metrics": d["id"] == ds})


def test_metrics_count_what_happened(client, imported):
    only(client, imported)
    m = client.get("/api/metrics").json()
    assert m["cost_per_hour"] is None and m["no_person"] is None  # nothing decided or entered yet
    assert m["qa_pass"]["part"] == 9 and m["qa_pass"]["whole"] == 16

    first = next(r for r in rows(client, imported) if not r["flags"])
    client.patch(f"/api/episodes/{first['id']}", json={"status": "kept"})
    client.post(f"/api/datasets/{imported}/apply-suggestions")
    edited = next(r for r in rows(client, imported) if r["status"] == "kept" and r["id"] != first["id"])
    client.put(f"/api/episodes/{edited['id']}/segments", json=[{"t_start": 0, "t_end": 1, "label": "reach"}])
    assert client.patch(f"/api/datasets/{imported}", json={"cost_eur": 90}).status_code == 200

    m = client.get("/api/metrics").json()
    assert (m["no_person"]["part"], m["no_person"]["whole"]) == (14, 16)
    hours = sum(r["duration_s"] for r in rows(client, imported) if r["status"] == "kept") / 3600
    assert m["usable_hours"] == pytest.approx(hours) and m["weeks"][-1]["hours"] == pytest.approx(hours)
    assert m["cost_per_hour"] == pytest.approx(90 / hours)

    client.patch(f"/api/datasets/{imported}", json={"in_metrics": False})
    m = client.get("/api/metrics").json()
    assert m["datasets"] == 0 and m["usable_hours"] == 0 and m["qa_pass"] is None


def test_label_checks_survive_reruns_and_edits(client, wait, imported):
    url = "/api/label-checks/next"
    seen = []
    for verdict in (True, True, False):
        s = client.get(url, params={"dataset_id": imported}).json()["segment"]
        seen.append((s["episode_id"], s["label"]))
        assert client.post("/api/label-checks", json={"segment_id": s["id"], "correct": verdict}).status_code == 201
    assert len(set(seen)) == 3
    wait(client.post(f"/api/datasets/{imported}/run", json={"stage": "segment"}))  # same labels again
    client.put(f"/api/episodes/{seen[2][0]}/segments", json=[{"t_start": 0, "t_end": 1, "label": "reach"}])
    accuracy = client.get(url, params={"dataset_id": imported}).json()["accuracy"]
    assert (accuracy["part"], accuracy["whole"]) == (2, 3)
    manual = next(r for r in rows(client, imported) if r["id"] == seen[2][0])["segments"][0]["id"]
    assert client.post("/api/label-checks", json={"segment_id": manual, "correct": True}).status_code == 409


def test_recording_details_reach_the_export(client, wait, imported):
    body = {"code": "P-01", "consent_version": "v1", "consent_date": "2026-12-23", "revenue_share_pct": 10}
    person = client.post("/api/contributors", json=body).json()["id"]
    assert client.post("/api/contributors", json=body).status_code == 409
    assert client.post("/api/contributors", json={"code": "Jane Doe"}).status_code == 422
    details = {"contributor_id": person, "protocol_version": "1", "hardware": "SO-101, wrist + top"}
    client.patch(f"/api/datasets/{imported}", json=details)
    client.post(f"/api/datasets/{imported}/apply-suggestions")
    v2 = wait(client.post(f"/api/datasets/{imported}/export"))["result"]["dataset_id"]
    root = client.get(f"/api/datasets/{v2}").json()["root"]
    recording = json.loads((Path(root) / "meta/datalab/manifest.json").read_text())["recording"]
    assert recording["contributor"] == "P-01" and recording["consent_version"] == "v1"
    assert recording["hardware"] == details["hardware"]
    assert client.patch(f"/api/datasets/{v2}", json=details).status_code == 409
    assert client.delete(f"/api/contributors/{person}").status_code == 409
    (c,) = client.get("/api/contributors").json()
    assert c["datasets"] == 1 and c["usable_hours"] > 0


def test_receipt_warns_when_training_differed(client, wait, imported):
    client.post(f"/api/datasets/{imported}/apply-suggestions")
    v2 = wait(client.post(f"/api/datasets/{imported}/export"))["result"]["dataset_id"]
    with session() as db:
        name = db.get(Dataset, v2).name
        runs = [TrainRun(dataset_id=d, steps=100, seed=s, status="done") for d, s in ((imported, 1), (v2, 1), (v2, 2))]
        db.add_all(runs)
        db.commit()

    def add(run):
        body = {"dataset_id": run.dataset_id, "train_run_id": run.id, "trials": 50, "successes": 20, "train_steps": 100}
        client.post("/api/evals", json=body)
        r = next(r for r in client.get("/api/receipts").json() if r["name"] == name)
        return r["comparisons"][0]["same_setup"] if r["comparisons"] else None

    assert [add(r) for r in runs] == [None, True, False]


def test_an_older_database_is_backed_up_and_extended(tmp_path):
    path = tmp_path / "datalab.db"
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE dataset (id INTEGER PRIMARY KEY, name VARCHAR NOT NULL, created_at DATETIME NOT NULL)")
    conn.execute("INSERT INTO dataset (name, created_at) VALUES ('mine', '2026-01-01')")
    conn.commit()
    conn.close()
    database._add_missing_columns(path)
    row = sqlite3.connect(path).execute("SELECT name, in_metrics, hardware, cost_eur FROM dataset").fetchone()
    assert row == ("mine", 1, "", None)
    (backup,) = tmp_path.glob("datalab.backup-*.db")
    assert [r[1] for r in sqlite3.connect(backup).execute("PRAGMA table_info(dataset)")] == ["id", "name", "created_at"]
    database._add_missing_columns(path)  # nothing left to do, so no second backup
    assert len(list(tmp_path.glob("datalab.backup-*"))) == 1
