"""Can a policy see what it needs to? Sharpness, exposure, frozen video, episode length.

Sharpness depends heavily on the scene, so each camera is compared with its own
median over the dataset; an absolute floor catches a dataset that is all blurry.
"""

import itertools

import cv2
import numpy as np

from datalab.core.registry import Check, ModuleResult, graded, register

BLUR_RATIO, BLUR_FLOOR = 0.4, 12.0
DARK, BRIGHT = 45, 215


@register
class QaVideo:
    name = "qa_video"
    title = "QA video"
    stage = "qa"
    sources = ("teleop", "egocentric")
    description = "Blur, exposure, frozen video, too-short episodes"

    @staticmethod
    def measure(episode, ctx) -> dict:
        out = {}
        for camera in ctx.cameras(episode):
            frames = ctx.frames(episode, camera)
            if not len(frames):
                out[camera] = None
                continue
            gray = [cv2.cvtColor(f, cv2.COLOR_RGB2GRAY) for f in frames]
            change = [float(cv2.absdiff(a, b).max()) for a, b in itertools.pairwise(gray)]
            sharpness = np.array([cv2.Laplacian(g, cv2.CV_64F).var() for g in gray])
            out[camera] = {
                "sharpness": float(np.median(sharpness)),
                "per_frame": sharpness,
                "brightness": float(np.mean([g.mean() for g in gray])),
                "frozen": float(np.mean([c < 8 for c in change])) if change else 0.0,
            }
        return out

    def run(self, episode, ctx) -> ModuleResult:
        everyone = ctx.population("video", lambda ep: self.measure(ep, ctx))
        flags, text, cameras = set(), {}, {}
        # Each check reports the worst camera.
        worst: dict[str, Check] = {}

        def add(check: Check) -> Check:
            if check.name not in worst or check.score < worst[check.name].score:
                worst[check.name] = check
            return check

        for camera, m in everyone[episode.id].items():
            if m is None:
                flags.add("unreadable_video")
                add(Check("Video readable", 0.0, False))
                continue
            typical = float(np.median([v[camera]["sharpness"] for v in everyone.values() if v.get(camera)]))
            ratio = m["sharpness"] / max(typical, 1e-6)
            cameras[camera] = {k: round(m[k], 2) for k in ("sharpness", "brightness", "frozen")}
            cameras[camera]["sharpness_vs_typical"] = round(ratio, 2)

            if not add(graded("Brightness", m["brightness"], [0, DARK, 90, 170, BRIGHT, 255], [0, 0.5, 1, 1, 0.5, 0])).ok:
                flags.add("too_dark" if m["brightness"] < DARK else "too_bright")
            else:
                # Skipped for dark pictures: with little contrast they always look blurry too.
                relative = graded("Sharpness", ratio, [0, BLUR_RATIO, 1], [0, 0.5, 1])
                absolute = graded("Sharpness", m["sharpness"], [0, BLUR_FLOOR, 2 * BLUR_FLOOR], [0, 0.5, 1])
                if not add(min(relative, absolute, key=lambda c: c.score)).ok:
                    flags.add("blurry")
                    limit = max(BLUR_RATIO * typical, BLUR_FLOOR)
                    text["blurry"] = f"blur {np.mean(m['per_frame'] < limit):.0%}"
            if m["frozen"] > 0.9:
                flags.add("frozen_video")
                add(Check("Video moves", 0.2, False))

        typical_s = float(np.median([e.duration_s for e in ctx.episodes]))
        # Egocentric clips naturally differ in length, so only an absolute minimum applies.
        share = episode.duration_s / typical_s if episode.source == "teleop" else 1.0
        length = graded("Length", min(share, episode.duration_s / 2), [0, 0.5, 0.8], [0, 0.5, 1])
        if not add(length).ok:
            flags.add("too_short")
            text["too_short"] = f"short {episode.duration_s:.1f} s"
        checks = sorted(worst.values(), key=lambda c: c.name != "Sharpness")
        return ModuleResult(
            min(c.score for c in checks),
            sorted(flags),
            checks,
            text,
            {"cameras": cameras, "typical_duration_s": round(typical_s, 2)},
        )
