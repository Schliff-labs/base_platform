"""An audit of public LeRobot datasets: what our checks find in data other people recorded.

    datalab audit-find     list candidates on the Hugging Face Hub    -> audit/candidates.json
    datalab audit-run      download, import and check each candidate  -> audit/results/<slug>.json
    datalab audit-report   add the results up                         -> audit/report.json, audit/report.md

Every dataset is pinned to the commit it was downloaded at, and every result records the
version of each check, so a number in the report can be traced back and reproduced.
Only audit-find and audit-run use the internet. Everything else stays offline.
"""

import json
import os
import shutil
import subprocess
from collections import Counter
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import select

from datalab import config, pipeline
from datalab.core.db import session
from datalab.core.lerobot_io import DatasetError
from datalab.core.models import Dataset, Episode, QAResult

# The gripper checks assume SO-100/SO-101 conventions (larger value = more open, see core/motion.py).
# Other arms are left out rather than judged with thresholds that were not made for them.
ROBOTS = ("so100", "so101")
FORMATS = ("v2.1", "v3.")
MIN_EPISODES = 10
MAX_GB = 3.0
WANTED_FILES = ["meta/**", "data/**", "videos/**"]
# Our own record-keeping, not a problem in the data: public datasets carry no consent record with us.
NOT_QUALITY = {"no_consent"}


def audit_dir(*parts: str) -> Path:
    path = config.subdir("audit").joinpath(*parts)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _slug(repo: str) -> str:
    return pipeline.slug(repo.replace("/", "__"))


@contextmanager
def online():
    """config.py turns the Hub off for the whole process. Turn it back on for one block only."""
    import huggingface_hub.constants as hub_constants

    before_env, before_const = os.environ.get("HF_HUB_OFFLINE"), hub_constants.HF_HUB_OFFLINE
    os.environ["HF_HUB_OFFLINE"], hub_constants.HF_HUB_OFFLINE = "0", False
    try:
        yield
    finally:
        hub_constants.HF_HUB_OFFLINE = before_const
        if before_env is None:
            os.environ.pop("HF_HUB_OFFLINE", None)
        else:
            os.environ["HF_HUB_OFFLINE"] = before_env


def _hub():
    import huggingface_hub

    return huggingface_hub


# ---------- find ----------


def judge(info: dict, files: list[tuple[str, int]]) -> str:
    """Why a dataset can't be audited, or "" if it can. `files` are (path, bytes)."""
    robot = str(info.get("robot_type") or "").lower().replace("_", "").replace("-", "")
    if not any(r in robot for r in ROBOTS):
        return f"robot {info.get('robot_type')!r} is not an SO-100 or SO-101"
    version = str(info.get("codebase_version", ""))
    if not version.startswith(FORMATS):
        return f"format {version or '?'} (v2.1 or v3 needed)"
    features = info.get("features", {})
    state = features.get("observation.state")
    if not state:
        return "no observation.state"
    names = state.get("names") or []
    if isinstance(names, dict):
        names = next(iter(names.values()), [])
    if not any("gripper" in str(n).lower() for n in names):
        return "no gripper in observation.state"
    if not any(f.get("dtype") == "video" for f in features.values()):
        return "no video"
    if int(info.get("total_episodes", 0)) < MIN_EPISODES:
        return f"{info.get('total_episodes', 0)} episodes (at least {MIN_EPISODES} needed)"
    size = sum(n for path, n in files if path.startswith(("meta/", "data/", "videos/")))
    if size > MAX_GB * 1e9:
        return f"{size / 1e9:.1f} GB (limit {MAX_GB:g} GB)"
    return ""


def find(limit: int = 20, scan: int = 300, progress=pipeline._quiet) -> dict:
    """The most downloaded LeRobot datasets that our checks can judge fairly."""
    hub = _hub()
    api = hub.HfApi()
    chosen, skipped = [], []
    with online():
        listed = list(api.list_datasets(filter="LeRobot", sort="downloads", limit=scan))
        for done, item in enumerate(listed):
            if len(chosen) >= limit:
                break
            progress(done, len(listed), item.id)
            try:
                meta = api.dataset_info(item.id, files_metadata=True)
                info_file = hub.hf_hub_download(
                    item.id, "meta/info.json", repo_type="dataset", revision=meta.sha
                )
                info = json.loads(Path(info_file).read_text())
            except Exception as exc:  # noqa: BLE001 - one bad repository must not end the search
                skipped.append({"repo": item.id, "reason": f"unreadable: {type(exc).__name__}"})
                continue
            files = [(s.rfilename, s.size or 0) for s in (meta.siblings or [])]
            reason = judge(info, files)
            if reason:
                skipped.append({"repo": item.id, "reason": reason})
                continue
            card = getattr(meta, "card_data", None) or {}
            chosen.append({
                "repo": item.id,
                "revision": meta.sha,
                "license": card.get("license") if hasattr(card, "get") else None,
                "downloads": getattr(item, "downloads", None),
                "robot_type": info.get("robot_type"),
                "format": info.get("codebase_version"),
                "episodes": int(info.get("total_episodes", 0)),
                "fps": info.get("fps"),
                "bytes": sum(n for path, n in files if path.startswith(("meta/", "data/", "videos/"))),
            })  # fmt: skip
    out = {
        "found_at": _now(),
        "scanned": len(listed),
        "rules": rules(),
        "datasets": chosen,
        "skipped": skipped,
    }
    (audit_dir() / "candidates.json").write_text(json.dumps(out, indent=2))
    return out


def rules() -> dict:
    return {"robots": list(ROBOTS), "formats": list(FORMATS), "min_episodes": MIN_EPISODES, "max_gb": MAX_GB}


# ---------- run ----------


def run(candidates: Path | None = None, only: list[str] | None = None, keep_downloads: bool = False,
        progress=pipeline._quiet) -> list[dict]:  # fmt: skip
    """Audits every candidate that has no result yet. Delete a result file to audit that dataset again."""
    listed = json.loads((candidates or audit_dir() / "candidates.json").read_text())["datasets"]
    summaries = []
    for n, entry in enumerate(listed):
        if only and entry["repo"] not in only:
            continue
        target = audit_dir("results") / f"{_slug(entry['repo'])}.json"
        if target.exists():
            summaries.append(json.loads(target.read_text()))
            continue
        progress(n, len(listed), entry["repo"])
        try:
            result = audit_one(entry, keep_downloads, progress)
        except Exception as exc:  # noqa: BLE001 - record it and go on with the next dataset
            result = {"repo": entry["repo"], "revision": entry.get("revision"), "status": "failed",
                      "error": f"{type(exc).__name__}: {exc}"[:500], "checked_at": _now()}  # fmt: skip
        target.write_text(json.dumps(result, indent=2))
        summaries.append(result)
    return summaries


def download(entry: dict) -> Path:
    folder = audit_dir("downloads") / _slug(entry["repo"])
    with online():
        _hub().snapshot_download(
            entry["repo"], repo_type="dataset", revision=entry["revision"], local_dir=folder,
            allow_patterns=WANTED_FILES,
        )  # fmt: skip
    return folder


def audit_one(
    entry: dict, keep_downloads: bool = False, progress=pipeline._quiet, source: Path | None = None
) -> dict:
    """`source` skips the download, for a copy that is already on disk."""
    name = f"audit_{_slug(entry['repo'])}"
    with session() as db:
        existing = db.exec(select(Dataset).where(Dataset.name == name, Dataset.version == 1)).first()
    if existing:
        dataset_id = existing.id
    else:
        folder = source or download(entry)
        try:
            # consent=False: nothing from someone else's dataset can ever be exported from the platform.
            dataset_id = pipeline.ingest_lerobot(str(folder), name, consent=False, progress=progress)[
                "dataset_id"
            ]
        finally:
            if not source and not keep_downloads:
                shutil.rmtree(folder, ignore_errors=True)
    pipeline.run_modules(dataset_id, "qa", progress=progress)
    return (
        entry | {"status": "done", "checked_at": _now(), "schliff_commit": _commit()} | summarize(dataset_id)
    )


def summarize(dataset_id: int) -> dict:
    with session() as db:
        dataset = db.get(Dataset, dataset_id)
        episodes = list(
            db.exec(select(Episode).where(Episode.dataset_id == dataset_id).order_by(Episode.index))
        )
        results = list(db.exec(select(QAResult).where(QAResult.episode_id.in_([e.id for e in episodes]))))
    by_episode: dict[int, list[QAResult]] = {}
    for r in results:
        by_episode.setdefault(r.episode_id, []).append(r)
    rows = []
    for e in episodes:
        mine = by_episode.get(e.id, [])
        rows.append({
            "index": e.index,
            "duration_s": round(e.duration_s, 2),
            "flags": sorted({f for r in mine for f in r.flags} - NOT_QUALITY),
            "flag_text": {k: v for r in mine for k, v in r.details.get("flag_text", {}).items() if k not in NOT_QUALITY},
        })  # fmt: skip
    flagged = [r for r in rows if r["flags"]]
    return {
        "task": dataset.task,
        "converted_from": dataset.converted_from or None,
        "episodes": len(rows),
        "duration_s": round(sum(r["duration_s"] for r in rows), 1),
        "flagged": len(flagged),
        "flagged_s": round(sum(r["duration_s"] for r in flagged), 1),
        "flags": dict(Counter(f for r in rows for f in r["flags"]).most_common()),
        "checks": {r.module: {"code": r.code_version, "settings": r.settings} for r in results},
        "episode_results": rows,
    }


def _commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=config.BACKEND_DIR,
                             capture_output=True, text=True, check=True)  # fmt: skip
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "datalab"], cwd=config.BACKEND_DIR,
                               capture_output=True, text=True, check=True).stdout.strip()  # fmt: skip
        return out.stdout.strip() + ("-dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return None


# ---------- report ----------


def report() -> dict:
    results = [json.loads(p.read_text()) for p in sorted(audit_dir("results").glob("*.json"))]
    done = [r for r in results if r.get("status") == "done"]
    if not done:
        raise DatasetError("No audited datasets yet. Run `datalab audit-find` and `datalab audit-run` first.")
    episodes = sum(r["episodes"] for r in done)
    flags = Counter()
    for r in done:
        flags.update(r["flags"])
    keys = ("repo", "revision", "license", "robot_type", "format", "task", "episodes", "duration_s", "flagged",
            "flagged_s", "flags", "schliff_commit")  # fmt: skip
    datasets = [
        {k: r.get(k) for k in keys} | {"flagged_share": r["flagged"] / max(r["episodes"], 1)} for r in done
    ]
    datasets.sort(key=lambda d: d["flagged_share"], reverse=True)
    commits = sorted({r.get("schliff_commit") or "unknown" for r in done})
    out = {
        "made_at": _now(),
        "datasets_audited": len(done),
        "datasets_failed": [
            {"repo": r["repo"], "error": r.get("error")} for r in results if r.get("status") != "done"
        ],
        "episodes": episodes,
        "hours": round(sum(r["duration_s"] for r in done) / 3600, 2),
        "flagged_episodes": sum(r["flagged"] for r in done),
        "flagged_share": sum(r["flagged"] for r in done) / episodes if episodes else 0.0,
        "flagged_hours": round(sum(r["flagged_s"] for r in done) / 3600, 2),
        "flags": {f: {"episodes": n, "share": n / episodes} for f, n in flags.most_common()},
        "rules": rules(),
        "schliff_commits": commits,
        "datasets": datasets,
    }
    (audit_dir() / "report.json").write_text(json.dumps(out, indent=2))
    (audit_dir() / "report.md").write_text(markdown(out))
    return out


def _pct(x: float) -> str:
    return f"{x:.0%}"


def markdown(r: dict) -> str:
    plural = "s" * (r["datasets_audited"] != 1)
    lines = [
        "# Audit of public LeRobot datasets",
        "",
        (
            f"{r['datasets_audited']} public SO-100 and SO-101 dataset{plural} from the Hugging Face Hub, "
            f"{r['episodes']:,} episodes, {r['hours']} hours. Made {r['made_at'][:10]}."
        ),
        "",
        (
            f"**{_pct(r['flagged_share'])} of episodes** ({r['flagged_episodes']:,}) were flagged by at least "
            f"one check, {r['flagged_hours']} hours in all."
        ),
        "",
        "## What was flagged",
        "",
    ]
    if r["flags"]:
        lines += ["| Flag | Episodes | Share |", "|---|---:|---:|"]
        lines += [f"| `{f}` | {v['episodes']:,} | {_pct(v['share'])} |" for f, v in r["flags"].items()]
    else:
        lines.append("No episode was flagged.")
    lines += ["", "## By dataset", "", "| Dataset | Episodes | Flagged | Most common flag | License |"]
    lines.append("|---|---:|---:|---|---|")
    for d in r["datasets"]:
        link = f"https://huggingface.co/datasets/{d['repo']}/tree/{d['revision']}"
        top = next(iter(d["flags"]), "–")
        lines.append(
            f"| [{d['repo']}]({link}) | {d['episodes']} | {_pct(d['flagged_share'])} | {top} | "
            f"{d['license'] or 'not stated'} |"
        )
    rules, commits = r["rules"], ", ".join(r["schliff_commits"])
    lines += [
        "",
        "## How this was made",
        "",
        (
            "- Datasets: the most downloaded LeRobot datasets on the Hub recorded with an SO-100 or SO-101 arm, "
            f"in format v2.1 or v3, with a gripper signal, video, at least {rules['min_episodes']} episodes and "
            f"at most {rules['max_gb']:g} GB. Each is pinned to the commit linked above."
        ),
        (
            f"- Checks: Schliff's automatic motion and video checks, code version {commits}. "
            "Each result file also records the exact version and settings of every check."
        ),
        (
            "- A flag is a suggestion, not a verdict. Nobody reviewed these episodes by hand, and a flagged "
            "episode can still be useful for training. The thresholds were tuned on our own SO-101 recordings."
        ),
        "- Ask us to re-check or remove a dataset at any time.",
    ]
    if r["datasets_failed"]:
        lines += ["", f"Could not be audited: {', '.join(f['repo'] for f in r['datasets_failed'])}."]
    return "\n".join(lines) + "\n"
