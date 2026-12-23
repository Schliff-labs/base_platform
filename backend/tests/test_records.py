"""What has to be recorded from the start, because it can't be added afterwards."""

import json
from pathlib import Path

from sqlmodel import select

from datalab.core import motion
from datalab.core.db import session
from datalab.core.models import QAResult, Trial
from datalab.core.registry import fingerprint, modules


def test_results_say_which_code_and_thresholds_made_them(client, imported):
    with session() as db:
        ep = client.get(f"/api/datasets/{imported}/episodes").json()[0]
        rows = {r.module: r for r in db.exec(select(QAResult).where(QAResult.episode_id == ep["id"]))}
    code, settings = fingerprint(modules()["qa_motion"])
    row = rows["qa_motion"]
    assert row.code_version == code and row.checked_at
    # Its own thresholds and those of the shared code it uses.
    assert row.settings == settings and settings["JUMP"] == 0.2 and settings["CARRY_TRAVEL"] == motion.CARRY_TRAVEL
    assert len({r.code_version for r in rows.values()}) == len(rows)
    assert ep["segments"][0]["code_version"] == fingerprint(modules()["segment_grasp"])[0]


def test_operator_session_customer_and_removed_flaws_reach_the_export(client, wait, imported, planted):
    url = f"/api/datasets/{imported}"
    assert client.post(f"{url}/recorded", json={"first": 0, "last": 7, "operator": "A", "session": "1"}).json() == {"episodes": 8}
    client.post(f"{url}/recorded", json={"first": 8, "last": 15, "operator": "B", "session": "2"})
    assert client.post(f"{url}/recorded", json={"first": 90, "last": 99, "operator": "B"}).status_code == 422
    assert client.post(f"{url}/recorded", json={"first": 0, "last": 1, "operator": "Jane Doe"}).status_code == 422
    assert client.get(url).json()["reuse"] == "none"  # nothing may be reused until someone says so
    assert client.patch(url, json={"customer": "C-01", "reuse": "results"}).json()["reuse"] == "results"
    assert client.patch(url, json={"reuse": "everything"}).status_code == 422

    client.post(f"{url}/apply-suggestions")
    v2 = wait(client.post(f"{url}/export"))["result"]["dataset_id"]
    d = client.get(f"/api/datasets/{v2}").json()
    text = (Path(d["root"]) / "meta/datalab/manifest.json").read_text()
    manifest = json.loads(text)
    assert str(Path.home()) not in text  # it goes to customers
    everyone = manifest["kept"] + manifest["dropped"]
    assert {e["parent_index"]: e["operator"] for e in everyone} == {i: "A" if i < 8 else "B" for i in range(16)}
    copies = client.get(f"/api/datasets/{v2}/episodes").json()
    assert {(e["operator"], e["session"]) for e in copies} == {("A", "1"), ("B", "2")}
    removed = manifest["removed"]
    assert removed == d["removed"]
    assert removed["episodes"] == len(planted[1]) and removed["of"] == 16 and removed["unflagged"] == 0
    assert set(planted[1].values()) <= set(removed["flags"])
    assert removed["checks"]["qa_motion"] == [fingerprint(modules()["qa_motion"])[0]]
    assert client.post(f"/api/datasets/{v2}/recorded", json={"first": 0, "last": 1}).status_code == 409


def test_every_trial_is_kept_in_order(client, imported):
    each = [
        {"start": "1", "success": True},
        {"start": "2", "success": False, "failure": "dropped"},
        {"start": "1", "success": True, "notes": "slow"},
    ]
    body = {"dataset_id": imported, "train_steps": 100, "trials": 3, "successes": 2, "each": each}
    row = client.post("/api/evals", json=body)
    assert row.status_code == 201
    stored = next(e for e in client.get("/api/evals").json() if e["id"] == row.json()["id"])["each"]
    assert [(t["number"], t["start"], t["success"], t["failure"]) for t in stored] == [
        (1, "1", True, ""), (2, "2", False, "dropped"), (3, "1", True, ""),
    ]  # fmt: skip
    assert client.post("/api/evals", json=body | {"successes": 3}).status_code == 422
    wrong = [each[0] | {"failure": "dropped"}]
    assert client.post("/api/evals", json=body | {"trials": 1, "successes": 1, "each": wrong}).status_code == 422
    assert client.delete(f"/api/evals/{row.json()['id']}").status_code == 204
    with session() as db:
        assert not db.exec(select(Trial).where(Trial.eval_run_id == row.json()["id"])).all()
