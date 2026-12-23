# Schliff data platform

Turns raw robot recordings into training-ready LeRobot datasets, and records whether that raised task success on the SO-101. Python pipeline and FastAPI in `backend/`, Next.js in `frontend/`.

```
backend/    Python: pipeline, FastAPI, CLI, tests. All data is in backend/data/
frontend/   Next.js UI. Talks to the backend only through /api
```

## Run

Needs `uv`, `pnpm` and `ffmpeg`.

```bash
make setup
make dev      # http://127.0.0.1:3000 (landing page), /datasets (platform)
make test
```

Both servers listen on this computer only.

## Sign-in and landing page

Sign-in is off until the first account exists. There is no public sign-up:

```bash
cd backend
uv run datalab user-add you@example.com      # asks for a password; run again to reset it
uv run datalab user-remove you@example.com   # removing the last account turns sign-in off
```

Create an account before making the platform reachable by anyone else.

- "Request a sample" entries appear in the platform under **Requests**.
- The result on the landing page comes from `frontend/lib/receipt.ts`. It says "pending" until you enter real trials.
- Set `NEXT_PUBLIC_SITE_URL` to the public address when building, so shared links show the preview picture.

## From demos to a receipt

1. Record with `lerobot-record`, then add the dataset folder in the UI. It is copied as **v1 raw**.
2. Choose **Run pipeline** to check quality and draft step labels, then work through the review queue (`K` keep, `R` reject, space to play).
3. Choose **Export to LeRobot**. The kept episodes become **v2 curated**, a normal LeRobot v3 dataset.
4. Train ACT on v1 and on v2 with the same steps, batch size and seed.
5. Run 20 trials with each policy and enter the results under **Eval runs**. The training page shows the `lerobot-rollout` command. Run it from the conda environment that has the motor drivers; this project's own environment doesn't include them.

The same steps without the UI:

```bash
cd backend
uv run datalab ingest ~/.cache/huggingface/lerobot/you/my_task my_task --consent
uv run datalab run my_task
uv run datalab keep-clean my_task
uv run datalab export my_task
uv run datalab eval-add my_task@2 <successes> <trials> <train steps>
```

## Quality checks

| Module | Flags |
|---|---|
| `ingest_meta` | no consent, dropped frames, invalid values, video length mismatch |
| `qa_video` | blurry, too dark, too bright, frozen video, too short |
| `qa_motion` | jerky, command jump, idle, failed grasp, regrasp |
| `qa_hands` | hands not visible (egocentric video only) |

A failed grasp is read from the gripper: a held object stops the jaws before they reach the commanded position. This assumes larger gripper values mean more open, as on the SO-101.

`datalab demo <dataset folder>` damages some episodes of a dataset in known ways and `datalab check-demo <name>` compares the flags with the truth. Use it after changing a threshold.

## Add a module

Put a file in `backend/datalab/modules/`. It is picked up by the CLI, API and UI after a restart.

```python
from datalab.core.registry import ModuleResult, register

@register
class MyCheck:
    name = "my_check"
    title = "My check"      # shown in the pipeline strip
    stage = "qa"            # or "segment"
    sources = ("teleop",)   # and/or "egocentric"
    description = "What it looks for"

    def run(self, episode, ctx) -> ModuleResult:
        signals = ctx.signals(episode)                          # state, action, time
        frames = ctx.frames(episode, ctx.cameras(episode)[0])   # RGB, 5 per second
        return ModuleResult(score=1.0, flags=[], details={})
```

## Limits

- The test bench card only checks whether two USB serial devices are plugged in. It doesn't talk to the arms.
- Egocentric video can be added and checked, but not labelled automatically or exported: it has no robot actions.
- Step labels are written to `meta/datalab/segments.parquet` in the export. ACT ignores them.
- Restarting the backend stops a running training.
