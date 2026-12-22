import itertools
import json
from pathlib import Path

import pandas as pd


def episodes(client, ds):
    return client.get(f"/api/datasets/{ds}/episodes").json()


def test_qa_finds_every_planted_defect_and_nothing_else(client, imported, planted):
    for ep in episodes(client, imported):
        expected = planted[1].get(ep["index"])
        if expected:
            assert expected in ep["flags"], (ep["index"], expected, ep["flags"])
        else:
            assert ep["flags"] == [], ep["index"]


def test_segments_are_ordered_and_match_the_drawn_grasp(client, imported, planted):
    ep = next(e for e in episodes(client, imported) if e["index"] not in planted[1])
    segs = ep["segments"]
    assert [s["label"] for s in segs] == ["reach", "grasp", "move", "place", "release"]
    assert all(a["t_end"] == b["t_start"] for a, b in itertools.pairwise(segs))
    release = segs[-1]["t_start"] / ep["duration_s"]
    assert abs(release - 0.77) < 0.05  # the drawing opens the jaws from 76% on


def test_export_keeps_only_reviewed_episodes_and_loads_in_lerobot(client, wait, imported, planted):
    before = episodes(client, imported)
    assert client.post(f"/api/datasets/{imported}/apply-suggestions").json() == {"kept": 9, "rejected": 7}
    first = next(e for e in before if not e["flags"])
    client.patch(f"/api/episodes/{first['id']}", json={"task": "a better sentence"})
    job = wait(client.post(f"/api/datasets/{imported}/export"))
    assert job["status"] == "done", job["error"]
    v2 = client.get(f"/api/datasets/{job['result']['dataset_id']}").json()
    assert (v2["version"], v2["kind"], v2["parent_id"], v2["episodes"]) == (2, "curated", imported, 9)

    # The robot data itself is unchanged for every kept episode.
    kept = [e for e in before if not e["flags"]]
    raw, out = (pd.concat(map(pd.read_parquet, sorted((Path(r) / "data").glob("**/*.parquet")))) for r in (planted[0], v2["root"]))
    for new, old in enumerate(kept):
        a, b = raw[raw.episode_index == old["index"]], out[out.episode_index == new]
        for column in ("action", "observation.state"):
            assert [list(x) for x in a[column]] == [list(x) for x in b[column]]

    copies = episodes(client, v2["id"])
    assert copies[0]["task"] == "a better sentence"
    assert copies[0]["parent_episode_id"] == first["id"]
    assert [s["label"] for s in copies[0]["segments"]] == [s["label"] for s in first["segments"]]
    manifest = json.loads((Path(v2["root"]) / "meta/datalab/manifest.json").read_text())
    assert {d["parent_index"] for d in manifest["dropped"]} == set(planted[1])
    assert len(pd.read_parquet(Path(v2["root"]) / "meta/datalab/segments.parquet")) == 45

    # Frozen once written.
    assert client.patch(f"/api/episodes/{copies[0]['id']}", json={"status": "rejected"}).status_code == 409


def test_export_refuses_when_nothing_is_kept(client, wait, imported):
    job = wait(client.post(f"/api/datasets/{imported}/export"))
    assert job["status"] == "failed" and "nothing to export" in job["error"]


def test_without_consent_nothing_is_exported(client, wait, clean_root):
    job = wait(client.post("/api/datasets/import", json={"path": str(clean_root), "name": "no consent"}))
    ds = job["result"]["dataset_id"]
    wait(client.post(f"/api/datasets/{ds}/run", json={"stage": "qa"}))
    rows = episodes(client, ds)
    assert all(e["flags"] == ["no_consent"] for e in rows)
    client.patch(f"/api/episodes/{rows[0]['id']}", json={"status": "kept"})
    assert wait(client.post(f"/api/datasets/{ds}/export"))["status"] == "failed"


def test_manual_labels_survive_a_rerun(client, wait, imported, planted):
    ep = next(e for e in episodes(client, imported) if e["index"] not in planted[1])
    url = f"/api/episodes/{ep['id']}/segments"
    assert client.put(url, json=[{"t_start": 0, "t_end": 1, "label": "reach", "text": "mine"}]).status_code == 200
    wait(client.post(f"/api/datasets/{imported}/run", json={"stage": "segment"}))
    assert [s["text"] for s in client.get(f"/api/episodes/{ep['id']}").json()["segments"]] == ["mine"]
    overlap = [{"t_start": 0, "t_end": 1, "label": "reach"}, {"t_start": 0.5, "t_end": 2, "label": "move"}]
    assert client.put(url, json=overlap).status_code == 422
    assert client.put(url, json=[{"t_start": 0, "t_end": 999, "label": "reach"}]).status_code == 422
