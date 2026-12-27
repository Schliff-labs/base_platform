"""Runs training as a child process, one at a time, and reads its log.

Robot recordings train an ACT policy with `lerobot-train`. Phone videos of a push train a small push policy.
"""

import json
import math
import re
import shlex
import signal
import subprocess
import sys
import threading
from pathlib import Path

from sqlmodel import select

from datalab import config
from datalab.core.db import session
from datalab.core.lerobot_io import DatasetError
from datalab.core.models import Dataset, TrainRun, now
from datalab.push import store

_lock = threading.Lock()
_procs: dict[int, subprocess.Popen] = {}
_stopped: set[int] = set()


def command(run: TrainRun, dataset: Dataset) -> list[str]:
    if run.policy == "push":
        return [
            sys.executable, "-m", "datalab.push.learn", run.output_dir, f"--steps={run.steps}", f"--batch={run.batch_size}",
            f"--seed={run.seed}", f"--device={run.device}", f"--log-every={run.log_freq}",
        ]  # fmt: skip
    return [
        str(config.BIN_DIR / "lerobot-train"),
        f"--dataset.repo_id=local/{Path(dataset.root).name}",
        f"--dataset.root={dataset.root}",
        f"--policy.type={run.policy}",
        f"--policy.device={run.device}",
        "--policy.push_to_hub=false",
        f"--output_dir={run.output_dir}",
        f"--job_name={dataset.name}_v{dataset.version}_{run.policy}",
        f"--batch_size={run.batch_size}",
        f"--steps={run.steps}",
        f"--save_freq={max(1, min(10_000, run.steps))}",
        f"--log_freq={run.log_freq}",
        f"--seed={run.seed}",
        "--env_eval_freq=0",
        "--trackio.enable=false",  # on by default, and it uploads to the user's Hugging Face account
    ]


def log_path(run_id: int) -> Path:
    return config.subdir("train_logs") / f"run_{run_id}.log"


def start(dataset_id: int, steps: int, batch_size: int = 8, seed: int = 1000, device: str = "mps") -> TrainRun:
    with _lock, session() as db:
        if _procs:
            raise DatasetError("A training run is already in progress. Two at once would slow both down.")
        dataset = db.get(Dataset, dataset_id)
        push = dataset.source == "egocentric"
        if push and device == "mps" and sys.platform != "darwin":
            device = "cpu"
        run = TrainRun(
            dataset_id=dataset_id, policy="push" if push else "act", steps=steps, batch_size=batch_size, seed=seed, device=device,
            log_freq=max(1, min(100, steps // 50)),
        )  # fmt: skip
        db.add(run)
        db.flush()
        run.output_dir = str(config.subdir("train") / f"run_{run.id}_{dataset.name}_v{dataset.version}")
        if push:
            store.for_training(dataset, Path(run.output_dir))
        cmd = command(run, dataset)
        with log_path(run.id).open("w") as log:
            log.write(shlex.join(cmd) + "\n")
            log.flush()
            proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=config.DATA_DIR)
        db.commit()
        _procs[run.id] = proc
    threading.Thread(target=_watch, args=(run.id, proc), daemon=True).start()
    return run


def _watch(run_id: int, proc: subprocess.Popen) -> None:
    code = proc.wait()
    with _lock, session() as db:
        run = db.get(TrainRun, run_id)
        run.finished_at = now()
        if run_id in _stopped:
            run.status = "stopped"
        elif code == 0:
            run.status = "done"
        else:
            run.status = "failed"
            lines = [x for x in log_path(run_id).read_text(errors="replace").splitlines() if x.strip()]
            run.error = lines[-1][-400:] if len(lines) > 1 else f"exit code {code}"
        db.add(run)
        db.commit()
        _procs.pop(run_id, None)
        _stopped.discard(run_id)


def stop(run_id: int) -> None:
    with _lock:
        proc = _procs.get(run_id)
        if proc is None:
            raise DatasetError("This run is not in progress")
        _stopped.add(run_id)
        proc.send_signal(signal.SIGINT)
    threading.Timer(15, lambda: proc.poll() is None and proc.kill()).start()


def shutdown() -> None:
    for run_id, proc in list(_procs.items()):
        _stopped.add(run_id)
        proc.terminate()


def recover() -> None:
    with session() as db:
        for run in db.exec(select(TrainRun).where(TrainRun.status == "running")):
            run.status, run.finished_at = "interrupted", now()
            db.add(run)
        db.commit()


_METRIC = re.compile(r"step:\S+ .*?\bloss:([\d.]+|nan|inf)")


def loss_curve(run: TrainRun) -> list[dict]:
    """LeRobot rounds the step in its log (1K, 2K), so count log lines instead."""
    path = log_path(run.id)
    if not path.exists():
        return []
    values = [float(m[1]) for m in map(_METRIC.search, path.read_text(errors="replace").splitlines()) if m]
    return [{"step": (i + 1) * run.log_freq, "loss": v} for i, v in enumerate(values) if math.isfinite(v)]


def checkpoint(run: TrainRun) -> str | None:
    path = Path(run.output_dir) / ("push_policy.pt" if run.policy == "push" else "checkpoints/last/pretrained_model")
    return str(path) if path.exists() else None


def virtual_test(run: TrainRun) -> dict | None:
    """How a push policy did on the virtual table."""
    path = Path(run.output_dir) / "result.json"
    return json.loads(path.read_text()) if run.policy == "push" and path.exists() else None


def rollout_command(run: TrainRun, dataset: Dataset, trials: int = 50) -> str | None:
    """What to run on the SO-101 to get the numbers for the eval card."""
    path = checkpoint(run)
    if not path:
        return None
    if run.policy == "push":
        return (
            "# once, and again whenever the arm, the cards or the camera moved\n"
            "uv run --extra robot datalab push-setup --port <FOLLOWER_PORT> --camera 0\n"
            f"uv run --extra robot datalab push-robot {run.id} --port <FOLLOWER_PORT> --camera 0 --times 10"
        )
    return " \\\n  ".join(
        [
            "lerobot-rollout",
            "--strategy.type=episodic",
            f"--policy.path={shlex.quote(path)}",
            "--robot.type=so101_follower --robot.port=<FOLLOWER_PORT> --robot.id=follower",
            '--robot.cameras="<same cameras as when recording>"',
            f"--dataset.repo_id=local/rollout_{dataset.name}_v{dataset.version}",
            f"--dataset.single_task={shlex.quote(dataset.task)}",
            f"--dataset.num_episodes={trials}",
            "--dataset.episode_time_s=30 --dataset.reset_time_s=10",
            "--dataset.push_to_hub=false",
        ]
    )
