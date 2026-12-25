"""Writes kept first-person videos as a folder a buyer can use without our platform.

    videos/episode_000.mov          the picture only, byte for byte what was checked
    episodes.parquet                one row per video: length, task, checksum, quality
    meta/datalab/segments.parquet   step labels
    meta/datalab/manifest.json      where it came from, what was left out and why
    README.md                       the dataset card

LeRobot's format needs robot states and actions. A person's video has neither, so this is not a LeRobot dataset.
"""

import shutil
from collections import Counter
from pathlib import Path

import pandas as pd

from datalab.core.lerobot_io import DatasetError, file_sha256
from datalab.core.models import Contributor, Dataset, Episode, QAResult, Segment
from datalab.core.video import VideoError, probe


def not_watched(kept: list[Episode]) -> list[int]:
    """Episodes kept without a person looking at them. No check finds faces, so a person has to."""
    return [e.index for e in kept if e.decided_by != "person"]


def _hands(qa: list[QAResult]) -> dict[int, float]:
    found = {r.episode_id: r.details.get("hands_visible_share") for r in qa if r.module == "qa_hands"}
    return {k: v for k, v in found.items() if v is not None}


def write(root: Path, kept: list[Episode], segments: list[Segment], qa: list[QAResult]) -> None:
    videos = root / "videos"
    videos.mkdir(parents=True)
    hands, steps = _hands(qa), Counter(s.episode_id for s in segments)
    rows = []
    for i, e in enumerate(kept):
        source = Path(e.uri)
        target = videos / f"episode_{i:03d}{source.suffix}"
        shutil.copyfile(source, target)
        info = probe(target)
        rows.append({
            "episode_index": i, "file": f"videos/{target.name}", "task": e.task, "duration_s": e.duration_s,
            "fps": e.fps, "width": info["width"], "height": info["height"], "sha256": e.checksum,
            "hands_visible_share": hands.get(e.id), "steps": steps[e.id],
        })  # fmt: skip
    pd.DataFrame(rows).to_parquet(root / "episodes.parquet", index=False)


def verify(root: Path, kept: list[Episode]) -> None:
    """Reads the folder back: every listed video is there, unchanged and playable."""
    table = pd.read_parquet(root / "episodes.parquet")
    if len(table) != len(kept):
        raise DatasetError(f"Export check failed: expected {len(kept)} episodes, found {len(table)}")
    for row in table.itertuples():
        path = root / row.file
        try:
            probe(path)
        except VideoError as exc:
            raise DatasetError(f"Export check failed: {row.file} can't be read ({exc})") from exc
        if file_sha256(path) != row.sha256:
            raise DatasetError(f"Export check failed: {row.file} is not the video that was checked")


def card(
    dataset: Dataset, version: int, contributor: Contributor | None, episodes: list[Episode], kept: list[Episode],
    segments: list[Segment], qa: list[QAResult], removed: dict,
) -> str:  # fmt: skip
    """Only what was measured or recorded. Anything missing says so, because a buyer reads this."""
    ids = {e.id for e in kept}
    total, usable = sum(e.duration_s for e in episodes), sum(e.duration_s for e in kept)
    hands = {k: v for k, v in _hands(qa).items() if k in ids}
    # A share for part of the videos would read as a share for all of them.
    seen = (
        sum(e.duration_s * hands[e.id] for e in kept) / usable if len(hands) == len(kept) and usable else None
    )
    labels = [s for s in segments if s.episode_id in ids]
    labelled = len({s.episode_id for s in labels})
    flags = ", ".join(f"`{f}` ({n})" for f, n in removed["flags"].items()) or "none"
    consent = contributor.consent_version if contributor else ""
    lines = [
        f"# {dataset.name} v{version}",
        "",
        f"First-person video. Task: {dataset.task or 'not recorded'}.",
        "",
        "| | |",
        "|---|---|",
        f"| Videos | {len(kept)} |",
        f"| Length | {usable / 60:.1f} min |",
        f"| Usable share of what was recorded | {usable / total:.0%} ({usable / 60:.1f} of {total / 60:.1f} min) |",
        f"| Frames with a hand in view | {'not measured' if seen is None else f'{seen:.0%} (at least one hand, 2 frames per second)'} |",
        f"| Step labels | {len(labels)}, in {labelled} of {len(kept)} videos |",
        f"| Left out | {removed['episodes']} of {removed['of']} videos. Flags on them: {flags} |",
        f"| Recorded by | {contributor.code if contributor else 'not recorded'} |",
        f"| Consent form | {consent or 'version not recorded'} |",
        f"| Camera | {dataset.hardware or 'not recorded'} |",
        f"| Recording protocol | {dataset.protocol_version or 'not recorded'} |",
        "",
        "## Privacy",
        "",
        (
            "Sound, location, dates and device details were removed at upload. Faces are not blurred automatically: "
            "a person watched every video and confirmed that no face can be recognised."
        ),
        "",
        "## Files",
        "",
        "- `episodes.parquet`: one row per video",
        "- `videos/`: the videos",
        "- `meta/datalab/segments.parquet`: step labels with start and end in seconds",
        "- `meta/datalab/manifest.json`: origin, checksums, and what was left out and why",
        "",
        "This is not a LeRobot dataset: a person's video has no robot states or actions.",
    ]
    return "\n".join(lines) + "\n"
