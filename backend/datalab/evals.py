"""The receipt: did curating the data raise task success on the robot?"""

from sqlmodel import select

from datalab import stats
from datalab.core.db import session
from datalab.core.models import Dataset, EvalRun


def _pool(runs: list[EvalRun]) -> dict:
    """Combines all trials that used the same policy and training length."""
    trials, successes = sum(r.trials for r in runs), sum(r.successes for r in runs)
    low, high = stats.wilson(successes, trials)
    return {
        "policy": runs[0].policy,
        "train_steps": runs[0].train_steps,
        "trials": trials,
        "successes": successes,
        "rate": successes / trials,
        "low": low,
        "high": high,
    }


def receipt(name: str) -> dict:
    with session() as db:
        versions = db.exec(select(Dataset).where(Dataset.name == name).order_by(Dataset.version)).all()
        runs = db.exec(select(EvalRun).where(EvalRun.dataset_id.in_([d.id for d in versions]))).all()
    cards = []
    for d in versions:
        groups: dict[tuple, list[EvalRun]] = {}
        for r in runs:
            if r.dataset_id == d.id:
                groups.setdefault((r.policy, r.train_steps), []).append(r)
        cards.append(
            {"dataset_id": d.id, "version": d.version, "kind": d.kind, "results": [_pool(g) for g in groups.values()]}
        )
    comparisons = []
    raw = next((c for c in cards if c["kind"] == "raw"), None)
    for card in cards:
        if card["kind"] != "curated" or raw is None:
            continue
        for b in card["results"]:
            for a in raw["results"]:
                # Different training lengths would mix two effects, so they are not compared.
                if (a["policy"], a["train_steps"]) != (b["policy"], b["train_steps"]):
                    continue
                counts = (a["successes"], a["trials"], b["successes"], b["trials"])
                diff, low, high = stats.difference(*counts)
                comparisons.append(
                    {"raw_version": raw["version"], "curated_version": card["version"], "raw": a, "curated": b}
                    | {"diff": diff, "low": low, "high": high, "p": stats.fisher_p(*counts)}
                )
    return {"name": name, "versions": cards, "comparisons": comparisons}
