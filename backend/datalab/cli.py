"""datalab ingest | run | keep-clean | export | eval-add | audit-find | audit-run | audit-report | user-add | demo | serve"""

from pathlib import Path
from typing import Annotated

import typer
from sqlmodel import select

from datalab import auth, config, evals, pipeline
from datalab.core.db import session
from datalab.core.lerobot_io import DatasetError
from datalab.core.models import Dataset, EvalRun

app = typer.Typer(help=__doc__, no_args_is_help=True, pretty_exceptions_enable=False)


def _find(ref: str) -> Dataset:
    """Accepts `name` (raw version) or `name@2`."""
    name, _, version = ref.partition("@")
    if version and not version.isdigit():
        raise typer.BadParameter(f"{ref}: expected name@number")
    with session() as db:
        found = db.exec(select(Dataset).where(Dataset.name == name, Dataset.version == int(version or 1))).first()
    if not found:
        raise typer.BadParameter(f"No dataset {ref}")
    return found


def _progress(done, total, message):
    typer.echo(f"  [{done}/{total}] {message}", err=True)


@app.command()
def ingest(
    path: Path,
    name: str,
    task: str = "",
    consent: Annotated[bool, typer.Option(help="The people recorded agreed to this use")] = False,
):
    """Import a LeRobot dataset folder (v3, or v2.1, which is converted) as version 1."""
    typer.echo(pipeline.ingest_lerobot(str(path), name, consent, task))


@app.command()
def run(dataset: str, stage: Annotated[str, typer.Option(help="qa, segment, or all")] = "all"):
    """Run the processing modules."""
    d = _find(dataset)
    for s in ("qa", "segment") if stage == "all" else (stage,):
        typer.echo(pipeline.run_modules(d.id, s, progress=_progress))


@app.command()
def keep_clean(dataset: str):
    """Keep unflagged episodes and reject flagged ones (only those not reviewed yet)."""
    typer.echo(pipeline.apply_suggestions(_find(dataset).id))


@app.command()
def export(dataset: str):
    """Write the kept episodes as the next version."""
    typer.echo(pipeline.export(_find(dataset).id, _progress))


@app.command()
def eval_add(dataset: str, successes: int, trials: int, train_steps: int, notes: str = ""):
    """Record robot trials, e.g. `datalab eval-add lego@2 14 20 50000`."""
    if not 0 <= successes <= trials or trials < 1:
        raise typer.BadParameter("successes must be between 0 and trials")
    d = _find(dataset)
    with session() as db:
        db.add(EvalRun(dataset_id=d.id, successes=successes, trials=trials, train_steps=train_steps, notes=notes))
        db.commit()
    for c in evals.receipt(d.name)["comparisons"]:
        typer.echo(
            f"v{c['raw_version']} {c['raw']['successes']}/{c['raw']['trials']} -> "
            f"v{c['curated_version']} {c['curated']['successes']}/{c['curated']['trials']}: "
            f"{c['diff']:+.0%} (95% interval {c['low']:+.0%} to {c['high']:+.0%}, p={c['p']:.2f})"
        )


@app.command()
def demo(source: Path, episodes: int = 20):
    """Copy a LeRobot dataset, damage some episodes, and score QA against the known answers."""
    from datalab.demo import plant_defects

    out = config.subdir("downloads") / f"{source.resolve().name}_planted"
    planted = plant_defects(source, out, episodes, clean=episodes - 7, progress=_progress)
    result = pipeline.ingest_lerobot(str(out), out.name, consent=True)
    pipeline.run_modules(result["dataset_id"], progress=_progress)
    typer.echo(f"Planted {planted}. Open dataset {out.name} in the UI, or see `datalab check-demo {out.name}`.")


@app.command()
def check_demo(dataset: str):
    """Compare QA flags with the planted defects."""
    import json

    from datalab.api.main import _episode_rows

    d = _find(dataset)
    planted = {int(k): v for k, v in json.loads((Path(d.root) / "planted_defects.json").read_text()).items()}
    with session() as db:
        rows = _episode_rows(db, d.id)
    for r in rows:
        expected = planted.get(r["index"])
        ok = expected in r["flags"] if expected else not r["flags"]
        typer.echo(f"{'ok  ' if ok else 'MISS'} ep {r['index']:>3} planted={expected or '-':<14} flags={r['flags']}")


@app.command()
def audit_find(limit: int = 20, scan: int = 300):
    """Find public SO-100/SO-101 LeRobot datasets on the Hub that the checks can judge. Needs the internet."""
    from datalab import audit

    found = audit.find(limit, scan, _progress)
    typer.echo(f"{len(found['datasets'])} of {found['scanned']} scanned can be audited:")
    for d in found["datasets"]:
        typer.echo(f"  {d['repo']:<50} {d['episodes']:>5} episodes  {d['bytes'] / 1e9:5.2f} GB  {d['license'] or '-'}")
    typer.echo(f"Saved to {audit.audit_dir() / 'candidates.json'}. Remove any you don't want, then run audit-run.")


@app.command()
def audit_run(
    only: Annotated[list[str] | None, typer.Option(help="Audit just this repository (repeatable)")] = None,
    keep_downloads: bool = False,
):
    """Download, import and check every candidate that has no result yet. Needs the internet."""
    from datalab import audit

    for r in audit.run(only=only, keep_downloads=keep_downloads, progress=_progress):
        if r.get("status") == "done":
            typer.echo(f"  {r['repo']:<50} {r['flagged']:>4}/{r['episodes']:<4} flagged  {dict(list(r['flags'].items())[:3])}")
        else:
            typer.echo(f"  {r['repo']:<50} FAILED {r.get('error')}")


@app.command()
def audit_local(path: Path, repo: str, revision: str = "local", license: str = ""):
    """Audit a dataset that is already on disk, e.g. one downloaded before. Offline."""
    from datalab import audit

    entry = {"repo": repo, "revision": revision, "license": license or None}
    result = audit.audit_one(entry, progress=_progress, source=path)
    (audit.audit_dir("results") / f"{audit._slug(repo)}.json").write_text(__import__("json").dumps(result, indent=2))
    typer.echo(f"{repo}: {result['flagged']}/{result['episodes']} flagged {result['flags']}")


@app.command()
def audit_report():
    """Add up all audit results into audit/report.json and audit/report.md. Offline."""
    from datalab import audit

    r = audit.report()
    typer.echo(f"{r['datasets_audited']} datasets, {r['episodes']} episodes, {r['flagged_share']:.0%} flagged.")
    typer.echo(f"Written to {audit.audit_dir() / 'report.md'}")


@app.command()
def user_add(email: str, password: Annotated[str, typer.Option(prompt=True, hide_input=True, confirmation_prompt=True)]):
    """Create an account, or reset its password. The first account turns sign-in on."""
    with session() as db:
        try:
            user = auth.set_password(db, email, password)
        except auth.AuthError as exc:
            raise typer.BadParameter(str(exc)) from exc
    typer.echo(f"{user.email} can now sign in. The platform requires sign-in while any account exists.")


@app.command()
def user_remove(email: str):
    """Delete an account. Removing the last one turns sign-in off."""
    with session() as db:
        if not auth.remove(db, email):
            raise typer.BadParameter(f"No account {email}")
        typer.echo("Removed." if auth.enabled(db) else "Removed. No accounts are left, so sign-in is off.")


@app.command()
def serve(port: int = 8000):
    """Start the API on localhost."""
    import uvicorn

    uvicorn.run("datalab.api.main:app", host="127.0.0.1", port=port)


def main():
    try:
        app()
    except DatasetError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise SystemExit(1) from exc
