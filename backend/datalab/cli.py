"""datalab ingest | run | keep-clean | export | eval-add | hands3d | push-setup | push-robot | user-add | demo | serve"""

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


Port = Annotated[str, typer.Option(help="USB port of the follower arm, from `lerobot-find-port`")]
CameraNo = Annotated[int, typer.Option(help="Camera above the table, from `lerobot-find-cameras opencv`")]
ArmName = Annotated[str, typer.Option(help="The --robot.id you calibrated the arm with")]


def _ready(text: str) -> None:
    typer.prompt(text, default="", show_default=False, prompt_suffix="")


@app.command()
def push_setup(port: Port, camera: CameraNo = 0, name: ArmName = "follower"):
    """Teach the arm where the table is: touch five points with it, by hand. Needs `--extra robot`."""
    import cv2

    from datalab.push import robot as r

    _ready("Fold the arm away so that the camera sees all four cards and the note, then press Enter")
    eye = r.Overhead(camera)
    try:
        view = eye()
        cv2.imwrite(str(config.subdir("push") / "camera.jpg"), view)
        table = r.read_table(view)
    except DatasetError as exc:
        raise DatasetError(f"{str(exc).rstrip('.')}. What the camera saw: {config.subdir('push') / 'camera.jpg'}") from exc
    finally:
        eye.close()
    out = config.subdir("push") / "touch_these.jpg"
    r.picture(table, r.places(table), out)
    typer.echo(f"Open this picture. It shows the numbered points: {out}")
    arm = r.SO101(port, name)
    try:
        _ready("The arm goes limp now. Hold it, then press Enter")
        arm.loose()
        r.set_up(arm, table, _ready, typer.echo)
    finally:
        arm.close()


@app.command()
def push_robot(
    run_id: int,
    port: Port,
    camera: CameraNo = 0,
    name: ArmName = "follower",
    times: Annotated[int, typer.Option(min=1, help="How many pushes, one after the other")] = 1,
):
    """Let the arm push the object by itself, with the policy of a training run. Needs `--extra robot`."""
    from datalab.core.models import TrainRun
    from datalab.push import robot as r
    from datalab.push.learn import Policy
    from datalab.training import checkpoint

    with session() as db:
        found = db.get(TrainRun, run_id)
    path = checkpoint(found) if found and found.policy == "push" else None
    if not path:
        raise typer.BadParameter(f"Run {run_id} has no finished push policy")
    policy = Policy.load(Path(path))
    _ready("Fold the arm away so that the camera sees the whole table, then press Enter")
    eye, arm, ends = r.Overhead(camera), None, []
    try:
        table = r.read_table(eye())
        shape, roll = r.load_set_up(table)
        arm = r.SO101(port, name)
        arm.loose()
        _ready("Hold the arm up with the gripper closed and pointing down, about 10 cm above the table, then press Enter")
        arm.hold()
        typer.echo("Let go and keep your hands away. Ctrl+C stops the arm and lifts it.")
        pusher = r.Pusher(arm, eye, shape, roll, table, policy)
        pusher.clear_view()
        for i in range(1, times + 1):
            _ready(f"Push {i} of {times}: put the object between the cards, take your hand away, press Enter")
            pusher.last = None
            try:
                ends.append(pusher.push(say=typer.echo))
            except DatasetError as exc:
                typer.echo(f"Stopped: {exc}")
                ends.append(float("inf"))
    except KeyboardInterrupt:
        typer.echo("Stopped.")
    finally:
        if arm:
            _ready("The arm goes limp now. Hold it, then press Enter")
            arm.close()
        eye.close()
    good = sum(e < r.SUCCESS_CM for e in ends)
    typer.echo(f"{good} of {len(ends)} on the note. Enter this under Eval runs, for training run {run_id}.")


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
