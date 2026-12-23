"""Splits a pick-and-place episode into reach / grasp / move / place / release.

Built on the longest hold. The result is a draft for a person to correct.
"""

import numpy as np

from datalab.core import motion
from datalab.core.models import Segment
from datalab.core.registry import ModuleResult, register

SETTLED = 0.08  # this close to the final grip width, the jaws have closed on the object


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

        labels = ("reach", "grasp", "move", "place", "release")
        # The hold is found as soon as the jaws lag behind the command. The grasp lasts until they settle.
        settled = m.grip[a:b] <= np.median(m.grip[a:b]) + SETTLED
        a += int(np.argmax(settled))

        if m.held_to_end:  # never put down, so there is no place or release to label
            cuts = [0, close, a, episode.n_frames]
            return ModuleResult(details={"hold": [a, b]}, segments=self.cut(episode, labels, cuts))

        # Place starts where the arm last slows down before letting go.
        speed = np.convolve(m.speed[a:b], np.ones(5) / 5, mode="same")
        fast = np.flatnonzero(speed > 0.3 * speed.max())
        place = a + int(fast[-1]) + 1 if len(fast) else b
        place = max(a + 1, min(place, b - max(2, int(0.2 * episode.fps))))

        cuts = [0, close, a, place, b, episode.n_frames]
        return ModuleResult(details={"hold": [a, b]}, segments=self.cut(episode, labels, cuts))

    @staticmethod
    def cut(episode, labels, cuts) -> list[Segment]:
        return [
            Segment(
                episode_id=episode.id,
                t_start=round(s / episode.fps, 3),
                t_end=round(e / episode.fps, 3),
                label=l,
            )
            for l, s, e in zip(labels, cuts, cuts[1:])
            if e > s
        ]
