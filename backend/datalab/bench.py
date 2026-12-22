"""Which robot arms are plugged in. Looks at USB serial ports only and never opens them."""

import sys
from pathlib import Path

ARMS = 2  # SO-101 leader + follower


def status() -> dict:
    # Each SO-101 controller board shows up as one USB modem port.
    pattern = "cu.usbmodem*" if sys.platform == "darwin" else "ttyACM*"
    ports = sorted(str(p) for p in Path("/dev").glob(pattern))
    return {"ports": ports, "arms": ARMS, "connected": len(ports) >= ARMS}
