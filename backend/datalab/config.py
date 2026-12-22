"""Paths and process-wide settings. Import this before anything from LeRobot."""

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("DATALAB_DATA", BACKEND_DIR / "data")).resolve()

# Everything here runs on local files. Offline mode makes sure LeRobot never
# looks up or uploads a dataset behind the user's back.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

BIN_DIR = Path(sys.executable).parent


def subdir(name: str) -> Path:
    path = DATA_DIR / name
    path.mkdir(parents=True, exist_ok=True)
    return path
