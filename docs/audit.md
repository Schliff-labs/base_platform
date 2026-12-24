# Audit of public robot datasets

What our checks find in data other people recorded. It proves the checks work on data that isn't ours, and it is something we can publish before we have customers.

## Run it

From `backend/`, on a machine that can reach huggingface.co:

```bash
uv run datalab audit-find            # top 20 that fit, out of the 300 most downloaded LeRobot datasets
# open data/audit/candidates.json and delete any you don't want
uv run datalab audit-run             # download, import, check. Safe to stop and start again
uv run datalab audit-report          # data/audit/report.md and report.json
```

- `audit-find --limit 40 --scan 600` looks further.
- `audit-run --only user/dataset` audits one. Delete its file in `data/audit/results/` to audit it again.
- `audit-local PATH user/dataset --revision <commit>` audits a copy that is already on disk. It doesn't need the internet.

Downloads are deleted after import unless you pass `--keep-downloads`. The imported copy stays in the platform as `audit_<name>`, so you can open any dataset in the UI and look at its flagged episodes.

## Which datasets

- Recorded with an SO-100 or SO-101 arm. The gripper checks assume that arm, so other arms are left out instead of being judged with thresholds that weren't made for them.
- LeRobot v2.1 or v3, with a gripper in `observation.state` and at least one video.
- At least 10 episodes and at most 3 GB.

`candidates.json` lists every skipped dataset with the reason.

## What a result records

Each dataset is pinned to the Hub commit it was downloaded at. Each result file records:

- the version and settings of every check;
- the Schliff commit;
- the flags of every episode.

A number in the report can be traced back to its source and reproduced. Public data has no consent record with us, so `no_consent` is not counted as a flaw. Audited data can never be exported from the platform.

## Before publishing

1. Open the three datasets with the most flags in the UI and watch 10 flagged episodes in each. If the flags are wrong on someone else's data, fix the checks first.
2. Write each flag as a suggestion, never a verdict. The report already says that nobody reviewed the episodes by hand.
3. Tell the authors of the datasets you name before the post goes out, and offer them the per-episode list. It's polite, and it's how this turns into conversations.
