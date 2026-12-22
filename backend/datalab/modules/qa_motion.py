"""Is this a demonstration worth imitating? Jerky motion, jumps, idling, failed grasps.

A held object stops the jaws before they reach the commanded position. An empty
gripper closes all the way. That gap tells a real grasp from a failed one
without looking at the video.
"""

import numpy as np

from datalab.core import motion
from datalab.core.registry import ModuleResult, register

JITTER_FLOOR, JITTER_RATIO = 0.06, 3.0
JUMP = 0.2
IDLE_SPEED, IDLE_SHARE = 0.05, 0.6
GRASP_TASK_SHARE = 0.4


@register
class QaMotion:
    name = "qa_motion"
    stage = "qa"
    sources = ("teleop",)
    description = "Jerky motion, command jumps, idle time, failed or repeated grasps"

    def run(self, episode, ctx) -> ModuleResult:
        everyone = motion.population(ctx)
        m = everyone[episode.id]
        flags, scores = [], [1.0]

        jitter_limit = max(JITTER_FLOOR, JITTER_RATIO * float(np.median([x.jitter for x in everyone.values()])))
        if m.jitter > jitter_limit:
            flags.append("jerky")
            scores.append(0.5 * jitter_limit / m.jitter)
        if m.max_jump > JUMP:
            flags.append("command_jump")
            scores.append(0.4)
        idle = float((m.speed < IDLE_SPEED).mean())
        if idle > IDLE_SHARE:
            flags.append("idle")
            scores.append(0.5)

        # Only judge grasps when holding something is clearly part of the task.
        holding = np.mean([bool(x.holds) for x in everyone.values()])
        grasp_task = m.has_grip_signal and holding >= GRASP_TASK_SHARE
        if grasp_task:
            if not m.holds:
                flags.append("failed_grasp")
                scores.append(0.1)
            elif len(m.holds) > 1:
                flags.append("regrasp")
                scores.append(0.6)
        return ModuleResult(
            round(min(scores), 3),
            flags,
            {
                "jitter": round(m.jitter, 4),
                "jitter_limit": round(jitter_limit, 4),
                "max_command_jump": round(m.max_jump, 3),
                "idle_share": round(idle, 3),
                "grasps": len(m.holds),
                "hold_s": round(sum(b - a for a, b in m.holds) / episode.fps, 2),
                "grasp_check": "on" if grasp_task else "off: too few episodes hold an object",
            },
        )
