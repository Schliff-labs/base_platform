"""Can a policy see what it needs to? Sharpness, exposure, frozen video, episode length.

Sharpness depends heavily on the scene, so each camera is compared with its own
median over the dataset; an absolute floor catches a dataset that is all blurry.
"""

import itertools

import cv2
import numpy as np

from datalab.core.registry import ModuleResult, register

BLUR_RATIO = 0.4
BLUR_FLOOR = 12.0
DARK, BRIGHT = 45.0, 215.0
SHORT_RATIO, SHORT_S = 0.5, 1.0


@register
class QaVideo:
    name = "qa_video"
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
            out[camera] = {
                "sharpness": float(np.median([cv2.Laplacian(g, cv2.CV_64F).var() for g in gray])),
                "brightness": float(np.mean([g.mean() for g in gray])),
                "frozen": float(np.mean([c < 8 for c in change])) if change else 0.0,
            }
        return out

    def run(self, episode, ctx) -> ModuleResult:
        everyone = ctx.population("video", lambda ep: self.measure(ep, ctx))
        flags, cameras, scores = [], {}, [1.0]
        for camera, m in everyone[episode.id].items():
            if m is None:
                flags.append("unreadable_video")
                scores.append(0.0)
                continue
            typical = float(np.median([v[camera]["sharpness"] for v in everyone.values() if v.get(camera)]))
            ratio = m["sharpness"] / max(typical, 1e-6)
            cameras[camera] = {k: round(v, 2) for k, v in m.items()} | {"sharpness_vs_typical": round(ratio, 2)}
            if m["brightness"] < DARK:
                flags.append("too_dark")
                scores.append(m["brightness"] / DARK * 0.5)
            elif m["brightness"] > BRIGHT:
                flags.append("too_bright")
                scores.append(0.4)
            # A dark picture has little contrast, so it would always look blurry too.
            elif ratio < BLUR_RATIO or m["sharpness"] < BLUR_FLOOR:
                flags.append("blurry")
                scores.append(min(0.5, ratio))
            if m["frozen"] > 0.9:
                flags.append("frozen_video")
                scores.append(0.2)
        typical_s = float(np.median([e.duration_s for e in ctx.episodes]))
        if episode.duration_s < SHORT_S or (
            episode.source == "teleop" and episode.duration_s < SHORT_RATIO * typical_s
        ):
            flags.append("too_short")
            scores.append(0.3)
        return ModuleResult(
            round(min(scores), 3), sorted(set(flags)), {"cameras": cameras, "typical_duration_s": round(typical_s, 2)}
        )
