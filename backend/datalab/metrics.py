"""The numbers to watch: cost, waste, automation, capacity, and label accuracy.

Counts raw recordings only (curated versions are copies), and only datasets marked `in_metrics`.
Anything that wasn't recorded comes back as None rather than a guess.
"""

from datetime import timedelta

from sqlalchemy import and_, func
from sqlmodel import Session, select

from datalab import evals, stats
from datalab.core.models import Contributor, Dataset, Episode, LabelCheck, QAResult, Segment, now

WEEKS = 8


def _share(part: int, whole: int) -> dict | None:
    if not whole:
        return None
    low, high = stats.wilson(part, whole)
    return {"part": part, "whole": whole, "share": part / whole, "low": low, "high": high}


def _qa(db: Session, dataset_ids: list[int]) -> dict | None:
    rows = db.exec(select(QAResult.episode_id, QAResult.flags).join(Episode).where(Episode.dataset_id.in_(dataset_ids)))
    flagged: dict[int, bool] = {}
    for episode_id, flags in rows:
        flagged[episode_id] = flagged.get(episode_id, False) or bool(flags)
    return _share(sum(not f for f in flagged.values()), len(flagged))


def label_accuracy(db: Session, dataset_ids: list[int]) -> dict | None:
    verdicts = db.exec(select(LabelCheck.correct).join(Episode).where(Episode.dataset_id.in_(dataset_ids))).all()
    return _share(sum(verdicts), len(verdicts))


def random_unchecked(db: Session, dataset_id: int) -> tuple[Segment, Episode] | None:
    judged = and_(
        LabelCheck.episode_id == Segment.episode_id,
        LabelCheck.label == Segment.label,
        LabelCheck.t_start == Segment.t_start,
    )
    return db.exec(
        select(Segment, Episode)
        .join(Episode, Episode.id == Segment.episode_id)
        .outerjoin(LabelCheck, judged)
        .where(Episode.dataset_id == dataset_id, Segment.origin == "auto", LabelCheck.id.is_(None))
        .order_by(func.random())
        .limit(1)
    ).first()


def _usable_hours(episodes: list[Episode]) -> float:
    return sum(e.duration_s for e in episodes if e.status == "kept" and e.consent) / 3600


def contributor(db: Session, c: Contributor) -> dict:
    ids = list(db.exec(select(Dataset.id).where(Dataset.contributor_id == c.id, Dataset.kind == "raw")))
    episodes = db.exec(select(Episode).where(Episode.dataset_id.in_(ids))).all()
    return {"datasets": len(ids), "usable_hours": _usable_hours(episodes), "qa_pass": _qa(db, ids)}


def overview(db: Session) -> dict:
    datasets = db.exec(select(Dataset).where(Dataset.kind == "raw", Dataset.in_metrics)).all()
    ids = [d.id for d in datasets]
    by_dataset: dict[int, list[Episode]] = {i: [] for i in ids}
    for e in db.exec(select(Episode).where(Episode.dataset_id.in_(ids))):
        by_dataset[e.dataset_id].append(e)
    episodes = [e for rows in by_dataset.values() for e in rows]

    # Money spent on recordings that gave nothing usable still counts; recordings with no cost entered don't.
    costed = [d for d in datasets if d.cost_eur is not None]
    cost, hours = sum(d.cost_eur for d in costed), sum(_usable_hours(by_dataset[d.id]) for d in costed)

    edited = set(db.exec(select(Segment.episode_id).where(Segment.origin == "manual")))
    decided = [e for e in episodes if e.decided_by]
    untouched = sum(e.decided_by == "auto" and e.id not in edited for e in decided)

    today = now().date()
    monday = today - timedelta(days=today.weekday())
    weeks = {monday - timedelta(weeks=i): 0.0 for i in reversed(range(WEEKS))}
    for d in datasets:
        added = d.created_at.date()
        week = added - timedelta(days=added.weekday())
        if week in weeks:
            weeks[week] += _usable_hours(by_dataset[d.id])

    receipts = [evals.receipt(name) for name in sorted({d.name for d in datasets if d.source == "teleop"})]
    return {
        "datasets": len(datasets),
        "left_out": len(db.exec(select(Dataset.id).where(Dataset.kind == "raw", Dataset.in_metrics.is_(False))).all()),
        "cost_per_hour": cost / hours if hours else None,
        "cost_eur": cost if costed else None,
        "costed": len(costed),
        "qa_pass": _qa(db, ids),
        "no_person": _share(untouched, len(decided)),
        "usable_hours": _usable_hours(episodes),
        "weeks": [{"week": str(k), "hours": v} for k, v in weeks.items()],
        "label_accuracy": label_accuracy(db, ids),
        "receipts": [{"name": r["name"], **c} for r in receipts for c in r["comparisons"]],
    }
