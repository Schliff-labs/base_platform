"""Small ffmpeg wrappers. A clip is one episode's slice of a (possibly shared) video file."""

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np


class VideoError(RuntimeError):
    pass


@dataclass(frozen=True)
class Clip:
    path: Path
    start: float
    duration: float
    fps: float

    @property
    def seek(self) -> list[str]:
        # Step back a quarter frame so rounding never drops the first frame,
        # without reaching the previous episode's last one.
        return ["-ss", f"{max(0.0, self.start - 0.25 / self.fps):.6f}", "-t", f"{self.duration:.6f}"]


def _run(cmd: list[str]) -> bytes:
    proc = subprocess.run(cmd, capture_output=True, check=False)
    if proc.returncode:
        raise VideoError(proc.stderr.decode(errors="replace").strip()[-500:] or f"{cmd[0]} failed")
    return proc.stdout


def probe(path: Path) -> dict:
    out = _run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries"]
        + ["stream=width,height,avg_frame_rate,codec_name:format=duration", "-of", "json", str(path)]
    )
    info = json.loads(out)
    if not info.get("streams") or not float(info.get("format", {}).get("duration", 0)):
        raise VideoError(f"{path.name} has no readable video stream")
    stream = info["streams"][0]
    num, den = (float(x) for x in stream["avg_frame_rate"].split("/"))
    if not num or not den:
        raise VideoError(f"{path.name} has no usable frame rate")
    return {
        "width": stream["width"],
        "height": stream["height"],
        "codec": stream["codec_name"],
        "fps": num / den,
        "duration": float(info["format"]["duration"]),
    }


# What a container may still say about itself after stripping. Everything else counts as personal.
HARMLESS_TAGS = {
    "major_brand", "minor_version", "compatible_brands", "encoder", "handler_name", "vendor_id", "language", "duration",
}  # fmt: skip


def strip_private(src: Path, folder: Path) -> Path:
    """Copies only the picture: no sound, location, device, dates or data tracks. Quality is unchanged.

    Reads the copy back and raises VideoError if anything private is left.
    """
    out = folder / f"{src.stem}.clean{'.mkv' if src.suffix.lower() in ('.mkv', '.webm') else '.mov'}"
    try:
        _run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", "-c", "copy"]
            + ["-map_metadata", "-1", "-map_chapters", "-1", str(out)]
        )
        info = json.loads(_run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(out)]))
        left = {s["codec_type"] for s in info["streams"]} - {"video"}
        for part in [info["format"], *info["streams"]]:
            left |= {tag for tag in part.get("tags", {}) if tag.lower() not in HARMLESS_TAGS}
        if left:
            raise VideoError(f"could not remove {', '.join(sorted(left))}")
    except BaseException:
        out.unlink(missing_ok=True)
        raise
    return out


def sample_frames(clip: Clip, fps: float = 5, width: int = 320) -> np.ndarray:
    """RGB frames, shape (n, h, w, 3), downscaled to `width`."""
    info = probe(clip.path)
    height = max(2, round(info["height"] * width / info["width"] / 2) * 2)
    raw = _run(
        ["ffmpeg", "-v", "error", *clip.seek, "-i", str(clip.path), "-an"]
        + ["-vf", f"fps={fps},scale={width}:{height}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    )
    frames = np.frombuffer(raw, np.uint8)
    return frames[: len(frames) // (width * height * 3) * (width * height * 3)].reshape(-1, height, width, 3)


def browser_preview(clip: Clip, out: Path) -> Path:
    """H.264 copy of the clip starting at t=0. LeRobot records AV1, which Safari often can't play."""
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(f".{os.getpid()}-{os.urandom(3).hex()}.mp4")
        try:
            _run(
                ["ffmpeg", "-v", "error", "-y", *clip.seek, "-i", str(clip.path), "-an", "-c:v", "libx264"]
                + ["-preset", "veryfast", "-crf", "23", "-g", "15", "-pix_fmt", "yuv420p"]
                + ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-movflags", "+faststart", str(tmp)]
            )
            tmp.rename(out)
        finally:
            tmp.unlink(missing_ok=True)
    return out
