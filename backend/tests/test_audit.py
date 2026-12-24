"""The open-dataset audit, with the Hugging Face Hub replaced by a local stand-in."""

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from datalab import audit

INFO = {
    "codebase_version": "v3.0", "robot_type": "so101_follower", "total_episodes": 16, "fps": 30,
    "features": {
        "observation.state": {"dtype": "float32", "names": ["shoulder_pan.pos", "gripper.pos"]},
        "observation.images.front": {"dtype": "video"},
    },
}  # fmt: skip
FILES = [("meta/info.json", 1_000), ("data/chunk-000/file-000.parquet", 50_000_000)]


def test_judge_accepts_a_small_so101_dataset():
    assert audit.judge(INFO, FILES) == ""


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"robot_type": "koch"}, "is not an SO-100 or SO-101"),
        ({"robot_type": "aloha"}, "is not an SO-100 or SO-101"),
        ({"codebase_version": "v2.0"}, "format v2.0"),
        ({"total_episodes": 4}, "4 episodes"),
        ({"features": {"observation.state": {"names": ["a", "b"]}, "x": {"dtype": "video"}}}, "no gripper"),
        ({"features": {"observation.state": {"names": ["gripper"]}}}, "no video"),
    ],
)
def test_judge_names_why_a_dataset_is_left_out(change, reason):
    assert reason in audit.judge(INFO | change, FILES)


def test_judge_reads_nested_names_and_spelling_variants():
    nested = INFO | {"robot_type": "SO-100", "features": INFO["features"] | {
        "observation.state": {"names": {"motors": ["pan", "Gripper"]}}}}  # fmt: skip
    assert audit.judge(nested, FILES) == ""


def test_judge_skips_datasets_over_the_size_limit():
    assert "GB" in audit.judge(INFO, FILES + [("videos/a.mp4", int(audit.MAX_GB * 1e9) + 1)])


class FakeHub:
    """Serves one good repository and one from a robot we don't judge."""

    def __init__(self, source: Path, tmp: Path):
        self.source, self.tmp = source, tmp
        self.infos = {"good/so101_pick": json.loads((source / "meta/info.json").read_text()),
                      "other/koch_pick": INFO | {"robot_type": "koch"}}  # fmt: skip
        self.infos["good/so101_pick"]["robot_type"] = "so101_follower"
        self.downloads = []
        hub = self

        class HfApi:
            def list_datasets(self, **kwargs):
                assert kwargs["filter"] == "LeRobot"
                return [SimpleNamespace(id=r, downloads=10) for r in hub.infos]

            def dataset_info(self, repo, files_metadata):
                files = [SimpleNamespace(rfilename=str(p.relative_to(hub.source)), size=p.stat().st_size)
                         for p in hub.source.rglob("*") if p.is_file()]  # fmt: skip
                return SimpleNamespace(sha=f"sha-{repo}", siblings=files, card_data={"license": "apache-2.0"})

        self.HfApi = HfApi

    def hf_hub_download(self, repo, filename, repo_type, revision):
        path = self.tmp / repo / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.infos[repo]))
        return str(path)

    def snapshot_download(self, repo, repo_type, revision, local_dir, allow_patterns):
        import huggingface_hub.constants as c

        assert c.HF_HUB_OFFLINE is False, "downloads must run with the Hub switched on"
        self.downloads.append((repo, revision))
        shutil.copytree(self.source, local_dir, dirs_exist_ok=True)
        (Path(local_dir) / "meta/info.json").write_text(json.dumps(self.infos[repo]))


def test_find_run_and_report(tmp_path, clean_root, monkeypatch):
    fake = FakeHub(clean_root, tmp_path)
    monkeypatch.setattr(audit, "_hub", lambda: fake)
    monkeypatch.setattr(audit, "MIN_EPISODES", 1)
    for name in ("candidates.json", "report.json"):
        (audit.audit_dir() / name).unlink(missing_ok=True)

    found = audit.find(limit=5)
    assert [d["repo"] for d in found["datasets"]] == ["good/so101_pick"]
    assert found["datasets"][0]["revision"] == "sha-good/so101_pick"
    assert found["datasets"][0]["license"] == "apache-2.0"
    assert "koch" in found["skipped"][0]["reason"]

    [result] = audit.run()
    assert result["status"] == "done", result.get("error")
    assert fake.downloads == [("good/so101_pick", "sha-good/so101_pick")]
    assert (
        result["episodes"] == 16 and result["flagged"] == 0
    )  # clean demonstrations; no_consent is not a data flaw
    assert {"qa_motion", "qa_video"} <= set(result["checks"])
    assert not (audit.audit_dir("downloads") / audit._slug("good/so101_pick")).exists(), (
        "the download is removed after import"
    )

    audit.run()  # a second run reuses the saved result instead of downloading again
    assert len(fake.downloads) == 1

    report = audit.report()
    assert report["datasets_audited"] == 1 and report["episodes"] == 16
    md = (audit.audit_dir() / "report.md").read_text()
    assert "good/so101_pick" in md and "sha-good/so101_pick" in md and "A flag is a suggestion" in md


def test_a_failing_dataset_is_recorded_and_the_rest_go_on(tmp_path, monkeypatch):
    listed = tmp_path / "candidates.json"
    listed.write_text(json.dumps({"datasets": [{"repo": "broken/one", "revision": "x"}]}))
    monkeypatch.setattr(audit, "download", lambda entry: (_ for _ in ()).throw(OSError("network down")))
    [result] = audit.run(listed)
    assert result["status"] == "failed" and "network down" in result["error"]
    (audit.audit_dir("results") / f"{audit._slug('broken/one')}.json").unlink()


def test_audited_data_can_never_be_exported(clean_root):
    from sqlmodel import select

    from datalab.core.db import session
    from datalab.core.models import Episode

    result = audit.audit_one({"repo": "someone/else", "revision": "r"}, source=clean_root)
    assert result["status"] == "done"
    with session() as db:
        assert not any(
            e.consent for e in db.exec(select(Episode).where(Episode.uri.contains("audit_someone")))
        )
