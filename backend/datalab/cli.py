"""datalab ingest | run | keep-clean | export | eval-add | hands3d | user-add | demo | serve"""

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
def export(
    dataset: str,
    no_faces: Annotated[bool, typer.Option(help="First-person video: you checked that no face is recognisable")] = False,
):
    """Write the kept episodes as the next version."""
    typer.echo(pipeline.export(_find(dataset).id, _progress, no_faces))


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
def hands3d(
    folder: Path,
    ruler_cm: Annotated[float, typer.Option(help="True distance between the two marks you touched")] = 0,
):
    """Find 3D hands in an iPhone recording (Stray Scanner folder). Needs `--extra hands`."""
    from datalab import hands3d as h

    r = h.process(folder, progress=_progress)
    typer.echo(f"Hand in view: {r['hand_in_view']:.0%} of {r['frames']} frames")
    typer.echo(f"Finger points with a measured distance: {r['points_measured']:.0%}")
    if ruler_cm:
        m = h.ruler(r["holds"])
        if not m:
            typer.echo("Found no two marks. Hold one index finger still on each mark for 2 seconds.")
        else:
            off = m["cm"] - ruler_cm
            verdict = "Good enough" if abs(off) <= 1 else "Usable for a demo, not for a robot" if abs(off) <= 2 else "Too far off"
            typer.echo(
                f"Marks: measured {m['cm']:.1f} cm, true {ruler_cm:g} cm, off by {off:+.1f} cm. {verdict}. "
                f"(held at {m['first'][0]:.1f} s and {m['second'][0]:.1f} s)"
            )
    typer.echo(f"Video and data: {r['folder']}")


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
