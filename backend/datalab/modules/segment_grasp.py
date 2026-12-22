"""Splits a pick-and-place episode into reach / grasp / move / place / release.

Built on the longest hold. The result is a draft for a person to correct.
"""

import numpy as np

from datalab.core import motion
from datalab.core.models import Segment
from datalab.core.registry import ModuleResult, register


@register
class SegmentGrasp:
    name = "segment_grasp"
    title = "Segment"
    stage = "segment"
    sources = ("teleop",)
    description = "Drafts reach / grasp / move / place / release from the gripper"

    def run(self, episode, ctx) -> ModuleResult:
        m = motion.population(ctx)[episode.id]
        hold = motion.main_hold(m)
        if hold is None:
            return ModuleResult(details={"reason": "no hold found"}, segments=[])
        a, b = hold

        # Grasp starts when the jaws leave their last wide-open position before the hold.
        before = m.grip[: a + 1]
        peak = before[max(0, a - int(2 * episode.fps)) :].max()
        close = int(np.flatnonzero(before >= 0.9 * peak)[-1])

        # Place starts where the arm last slows down before letting go.
        speed = np.convolve(m.speed[a:b], np.ones(5) / 5, mode="same")
        fast = np.flatnonzero(speed > 0.3 * speed.max())
        place = a + int(fast[-1]) + 1 if len(fast) else b
        place = max(a + 1, min(place, b - max(2, int(0.2 * episode.fps))))

        cuts = [0, close, a, place, b, episode.n_frames]
        labels = ("reach", "grasp", "move", "place", "release")
        segments = [
            Segment(episode_id=episode.id, t_start=round(s / episode.fps, 3), t_end=round(e / episode.fps, 3), label=l)
            for l, s, e in zip(labels, cuts, cuts[1:])
            if e > s
        ]
        return ModuleResult(details={"hold": [a, b]}, segments=segments)
