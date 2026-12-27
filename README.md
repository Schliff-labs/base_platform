# Schliff data platform

Turns raw robot recordings into training-ready LeRobot datasets, and records whether that raised task success on the SO-101. Python pipeline and FastAPI in `backend/`, Next.js in `frontend/`, public site in `site/`.

```
backend/    Python: pipeline, FastAPI, CLI, tests. All data is in backend/data/
frontend/   Next.js UI. Talks to the backend only through /api
site/       Public landing page and request form. Hosted separately, no access to datasets
```

## Run

Needs `uv`, `pnpm` and `ffmpeg`.

```bash
make setup
make dev      # platform on http://127.0.0.1:3000, public site on http://127.0.0.1:3001
make test
```

All of them listen on this computer only.

## Sign-in

Sign-in is off until the first account exists. There is no public sign-up:

```bash
cd backend
uv run datalab user-add you@example.com      # asks for a password; run again to reset it
uv run datalab user-remove you@example.com   # removing the last account turns sign-in off
```

Create an account before making the platform reachable by anyone else.

## Public site

`site/` is a separate app with the landing page, request form, Impressum and privacy policy. It holds no
datasets and has no access to the platform. It needs a host that runs Node 20 or newer, and a Postgres database.

1. Fill in `site/lib/legal.ts` and have the Impressum and privacy policy checked. The build stops until this is done.
2. Set `NEXT_PUBLIC_SITE_URL` and `DATABASE_URL` on the host (see `site/.env.example`).
3. Use `site/` as the root folder, `pnpm build` to build and `pnpm start` to run.

Read the requests in the platform under **Requests** by starting it with the same database:

```bash
SITE_DATABASE_URL=postgres://... make dev
```

Without a database, the local site hands requests to the local platform. Requests are deleted after 12 months.

## Recording with an SO-101

Run these from your LeRobot environment. `push_to_hub` is **on** by default in LeRobot, which uploads the recording.

```bash
lerobot-find-cameras opencv      # note the number of the wrist and the top camera
lerobot-record \
  --robot.type=so101_follower --robot.port=<FOLLOWER_PORT> --robot.id=follower \
  --teleop.type=so101_leader --teleop.port=<LEADER_PORT> --teleop.id=leader \
  --robot.cameras="{wrist: {type: opencv, index_or_path: 0, width: 640, height: 480, fps: 30}, top: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}}" \
  --dataset.repo_id=local/block_in_bowl --dataset.single_task="Put the block in the bowl" \
  --dataset.num_episodes=10 --dataset.episode_time_s=30 --dataset.reset_time_s=10 \
  --dataset.push_to_hub=false
```

LeRobot adds the date and time to the folder name, under `~/.cache/huggingface/lerobot/local/`.
Import that folder, then fill in **Recording details** on the dataset page.

## Comparing raw and refined

1. Export the kept episodes, then train on v1 and on the new version with the same steps, batch size and seed.
2. Run 50 trials with each policy from the same marked start positions.
3. On the training run, choose **Enter the result**. This links the trials to the run, so differing setups are pointed out.

**Label check** measures how often automatic labels are right, and **Metrics** tracks cost, QA pass rate, automation
and usable hours. Turn off **Count in metrics** for demo data.

When an update adds database columns, the backend first saves a copy as `backend/data/datalab.backup-<date>.db`.

## From demos to a receipt

1. Record with `lerobot-record`, then add the dataset folder in the UI. It is copied as **v1 raw**. LeRobot v2.1 datasets are converted to v3 on the way in; the original folder is not changed.
2. Choose **Run pipeline** to check quality and draft step labels, then work through the review queue (`K` keep, `R` reject, space to play).
3. Choose **Export to LeRobot**. The kept episodes become **v2 curated**, a normal LeRobot v3 dataset.
4. Train ACT on v1 and on v2 with the same steps, batch size and seed.
5. Run 50 trials with each policy and enter them one by one under **Eval runs**, with the start position and how each failure happened. The training page shows the `lerobot-rollout` command. Run it from the conda environment that has the motor drivers; this project's own environment doesn't include them.

The same steps without the UI:

```bash
cd backend
uv run datalab ingest ~/.cache/huggingface/lerobot/you/my_task my_task --consent
uv run datalab run my_task
uv run datalab keep-clean my_task
uv run datalab export my_task
uv run datalab eval-add my_task@2 <successes> <trials> <train steps>
```

## First-person video

Add videos under **Datasets**, choose **Egocentric video**, then run the pipeline. Watch every video, keep or reject it,
and choose **Export dataset**. You get a folder with the videos, `episodes.parquet`, step labels, the manifest and a
dataset card (`README.md`) that holds only what was measured or recorded. It is not a LeRobot dataset, because a
person's video has no robot states or actions.

```bash
uv run datalab export my_task --no-faces     # only after you checked every kept video
```

## Learn a push from phone videos

Shows the whole way from a phone video to a robot, on a task small enough for a laptop: a hand pushes an object onto a
mark, and an SO-101 follower does it afterwards. No leader arm and no teleoperation.

**Table.** Four equal playing cards of 5.9 × 9.1 cm as corners (they give the scale; for another size change `CARD_CM` in
`push/track.py`), a yellow note as the goal, and a white round object. Tested on a wooden table with blue cards.

**Videos.** Film from above, one push per video, starting from different places. Pinch your fingers and push the
**edge** of the object. Keep at least three cards fully in the first picture. The phone may move a little.

1. Upload the videos together under **Datasets**, as **Egocentric video**.
2. On the dataset page choose **Find the paths**, then watch each checked video. Reject the ones that don't fit.
3. Choose **Train on … videos**. The result shows how the policy does on a virtual table.
4. Let the arm try. The training page shows the commands with the right run number:

```bash
cd backend
uv run --extra robot lerobot-find-port                # the USB port of the arm
uv run --extra robot lerobot-find-cameras opencv      # the number of the camera above the table
uv run --extra robot datalab push-setup --port <FOLLOWER_PORT> --camera 0
uv run --extra robot datalab push-robot <run> --port <FOLLOWER_PORT> --camera 0 --times 10
```

`push-setup` numbers five points in a picture. You touch each with the closed gripper, moving the arm by hand. It then
knows where the arm stands and says which places it can't reach. Fix the camera above the table and leave it, the arm and
the cards where they are. If one of them moves, do the set-up again.

**Safety.** The finger moves at 10 cm per second at most and pushes at 5. The arm lifts and stops when the object is lost,
when it would leave its reach, and on Ctrl+C. Keep a hand near the power plug for the first tries.

**What is learned and what isn't.** Direction and speed of the push come from the videos. Two rules are written by hand:
going behind the object before the push, and staying behind it, because a robot pushes with one finger and it slips off.
The virtual table is much easier than a real one, so its result says that the policy learned to steer, nothing more.

The code is in `backend/datalab/push/`. **It has not been run on a real arm yet**, only on a simulated one.

## Quality checks

| Module | Flags |
|---|---|
| `ingest_meta` | no consent, dropped frames, invalid values, video length mismatch |
| `qa_video` | blurry, too dark, too bright, frozen video, too short |
| `qa_motion` | jerky, command jump, idle, no grasp, failed grasp, picked up more than once, object never released |
| `qa_hands` | hands not visible (egocentric video only) |

A failed grasp is read from the gripper: a held object stops the jaws before they reach the commanded position. This assumes larger gripper values mean more open, as on the SO-101.

`datalab demo <dataset folder>` damages some episodes of a dataset in known ways and `datalab check-demo <name>` compares the flags with the truth. Use it after changing a threshold.

## What is recorded with the results

- **Every check result** stores its thresholds and a short hash of the code that made it. The hash changes by itself when a module or the shared measuring code changes, so results from different months can be told apart.
- **Every episode** can carry an operator and a session code. Set them on the dataset page.
- **Every dataset** can carry a customer code and what that customer lets us keep. The default is nothing. The platform records this choice; it does not enforce it.
- **Every export** lists in `meta/datalab/manifest.json` which flaws were removed and which check versions found them.

## 3D hands from an iPhone Pro

Records where each finger was, in centimetres. Needs an iPhone Pro with LiDAR and the free app
[Stray Scanner](https://github.com/strayrobots/scanner), which keeps recordings on the phone.

Check the accuracy first. Mark two points 20 cm apart, hold one index finger still on each for 2 seconds, then:

```bash
cd backend
uv run --extra hands datalab hands3d ~/path/to/recording --ruler-cm 20
```

It prints the measured distance and writes `hands.mp4` and `hands.parquet` to `data/hands3d/`. A finger point whose
distance the LiDAR couldn't measure is left empty. This is not part of the dataset import yet.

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
- Uploaded videos are stored without sound, location, dates or device details. Your original file is not changed, and faces are not blurred.
- Egocentric video is not labelled automatically, and step names are limited to reach, grasp, move, place and release.
- Faces are not detected. Exporting egocentric video needs a person to have watched and kept every video, and to confirm that no face is recognisable.
- Step labels are written to `meta/datalab/segments.parquet` in the export. ACT ignores them.
- Restarting the backend stops a running training.
