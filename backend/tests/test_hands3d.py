"""3D hands from a phone recording, on a made-up scene whose true distances are known."""

import subprocess

import cv2
import numpy as np
import pandas as pd
import pytest
from typer.testing import CliRunner

from datalab import hands3d
from datalab.cli import app
from datalab.core.phone_capture import CaptureError, PhoneCapture

W, H, DW, DH = 640, 480, 256, 192
LENS = (500.0, 500.0, 320.0, 240.0)
FPS = 30
A, B = np.array([-0.10, 0.0, 0.0]), np.array([0.10, 0.0, 0.0])  # two marks, 20 cm apart, in the room


def _camera(t):
    """A head above the table that looks down, sways 6 cm and tilts. Returns camera-to-world and a quaternion."""
    position = np.array([0.06 * np.sin(t), 0.45 + 0.03 * np.sin(1.7 * t), 0.02 * np.cos(t)])
    angle = np.pi / 2 + 0.12 * np.sin(1.3 * t)  # about x: from looking ahead (camera axes) to looking down
    q = np.array([np.sin(angle / 2), 0, 0, np.cos(angle / 2)])
    c, s = np.cos(angle), np.sin(angle)
    return position, np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), q


def _tip(t):
    """Rests on A for 2 s, moves for 1 s, rests on B for 2 s."""
    return A + (B - A) * np.clip(t - 2, 0, 1)


def _hand(t):
    """21 points within a few centimetres. Point 8 is the index fingertip."""
    spread = np.random.default_rng(1).uniform(-0.04, 0.04, (21, 3)) * [1, 0.3, 1]
    spread[8] = 0
    return _tip(t) + spread


@pytest.fixture
def recording(tmp_path):
    folder = tmp_path / "rec"
    (folder / "depth").mkdir(parents=True)
    (folder / "confidence").mkdir()
    noise = np.random.default_rng(0)
    rows, pixels = ["timestamp, frame, x, y, z, qx, qy, qz, qw, fx, fy, cx, cy"], []
    fx, fy, cx, cy = LENS
    for i in range(5 * FPS):
        t = i / FPS
        position, rotation, q = _camera(t)
        points = (_hand(t) - position) @ rotation
        uv = np.column_stack([points[:, 0] / points[:, 2] * fx + cx, points[:, 1] / points[:, 2] * fy + cy])
        pixels.append(uv + noise.normal(0, 1, uv.shape))
        depth = np.full((DH, DW), 0.60)
        for (u, v), z in zip(uv, points[:, 2], strict=True):
            x, y = int(u * DW / W), int(v * DH / H)
            depth[max(0, y - 1) : y + 2, max(0, x - 1) : x + 2] = z
        x, y = int(uv[8, 0] * DW / W), int(uv[8, 1] * DH / H)
        depth[max(0, y - 1) : y + 2, max(0, x - 1) : x + 2] = points[8, 2]
        depth += noise.normal(0, 0.003, depth.shape)
        cv2.imwrite(str(folder / f"depth/{i:06d}.png"), (depth * 1000).astype(np.uint16))
        cv2.imwrite(str(folder / f"confidence/{i:06d}.png"), np.full((DH, DW), 2, np.uint8))
        rows.append(", ".join(map(str, [100 + t, f"{i:06d}", *position, *q, *LENS])))
    (folder / "odometry.csv").write_text("\n".join(rows) + "\n")
    source = f"color=gray:size={W}x{H}:rate={FPS}:duration=5"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, str(folder / "rgb.mp4")], check=True
    )
    return folder, lambda rgb, ms: [("right", pixels[round(ms / 1000 * FPS)])]


def test_measures_the_ruler_although_the_head_moves(recording, tmp_path):
    folder, detect = recording
    result = hands3d.process(folder, tmp_path / "out", detect)
    assert result["frames"] == 150 and result["hand_in_view"] == 1.0
    measured = hands3d.ruler(result["holds"])
    assert measured["cm"] == pytest.approx(20, abs=0.7)
    assert measured["first"][1] <= 2.4 and measured["second"][0] >= 2.6
    table = pd.read_parquet(tmp_path / "out/hands.parquet")
    assert len(table) == 150 * 21 and (tmp_path / "out/hands.mp4").stat().st_size > 1000


def test_a_hidden_fingertip_is_left_empty(recording):
    folder, detect = recording
    frame = next(PhoneCapture(folder).frames())
    pixels = detect(None, 0)[0][1]
    frame.depth[:] = 0.45
    x, y = int(pixels[8, 0] * DW / W), int(pixels[8, 1] * DH / H)
    frame.depth[y - 2 : y + 3, x - 2 : x + 3] = 0.9  # the LiDAR hit something far behind the finger
    hand = hands3d.lift(frame, "right", pixels)
    assert np.isnan(hand.world[8]).all() and np.isfinite(hand.world[:, 0]).sum() >= 15


def test_untrusted_depth_gives_no_position(recording):
    folder, detect = recording
    frame = next(PhoneCapture(folder).frames())
    frame.confidence[:] = 0
    assert np.isnan(hands3d.lift(frame, "right", detect(None, 0)[0][1]).world).all()


def test_no_second_mark_means_no_result():
    here = {"side": "right", "from": 0.0, "to": 1.0, "at": np.zeros(3)}
    near = here | {"at": np.array([0.02, 0, 0])}
    other_hand = here | {"side": "left", "at": np.array([0.3, 0, 0])}
    assert hands3d.ruler([here, near, other_hand]) is None


def test_a_wrong_folder_says_what_is_missing(tmp_path):
    with pytest.raises(CaptureError, match=r"no rgb\.mp4"):
        PhoneCapture(tmp_path)


def test_command_compares_with_the_true_distance(recording, monkeypatch):
    folder, detect = recording
    monkeypatch.setattr(hands3d, "detector", lambda: detect)
    result = CliRunner().invoke(app, ["hands3d", str(folder), "--ruler-cm", "20"])
    assert result.exit_code == 0, result.output
    assert "Good enough" in result.output
    result = CliRunner().invoke(app, ["hands3d", str(folder), "--ruler-cm", "30"])
    assert "Too far off" in result.output
