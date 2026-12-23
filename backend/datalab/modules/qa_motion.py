"""Is this a demonstration worth imitating? Jerky motion, jumps, idling, failed grasps.

A held object stops the jaws before they reach the commanded position. An empty
gripper closes all the way. That gap tells a real grasp from a failed one
without looking at the video.
"""

import numpy as np

from datalab.core import motion
from datalab.core.registry import Check, ModuleResult, graded, register

JITTER_FLOOR, JITTER_RATIO = 0.06, 3.0
JUMP = 0.2
IDLE_SPEED, IDLE_SHARE = 0.05, 0.6
GRASP_TASK_SHARE = 0.4


@register
class QaMotion:
    name = "qa_motion"
    title = "QA motion"
    stage = "qa"
    sources = ("teleop",)
    description = "Jerky motion, command jumps, idle time, failed or repeated grasps, object never released"

    def run(self, episode, ctx) -> ModuleResult:
        everyone = motion.population(ctx)
        m = everyone[episode.id]
        checks, flags, text = [], [], {}

        # Only judge grasps when holding something is clearly part of the task.
        holding = np.mean([bool(x.holds) for x in everyone.values()])
        grasp_task = m.has_grip_signal and holding >= GRASP_TASK_SHARE
        if grasp_task:
            checks.append(Check("Gripper closed on object", None, bool(m.holds)))
            if m.holds:
                checks.append(Check("Object released at the end", None, not m.held_to_end))
                if m.held_to_end:
                    flags.append("not_released")
            else:
                # Closing on nothing is a failed grasp. Never closing at all is a different problem.
                flags.append("failed_grasp" if m.tried else "no_grasp")
            # Adjusting the grip before lifting is fine. Carrying the object twice means it was dropped.
            if len(m.carries) > 1:
                flags.append("regrasp")
                text["regrasp"] = f"picked up {len(m.carries)} times"
                checks.append(Check("Carried in one go", None, False))

        limit = max(JITTER_FLOOR, JITTER_RATIO * float(np.median([x.jitter for x in everyone.values()])))
        checks.append(graded("Motion smoothness", m.jitter, [0, limit, 3 * limit], [1, 0.5, 0]))
        if not checks[-1].ok:
            flags.append("jerky")
        checks.append(graded("Command continuity", m.max_jump, [JUMP / 2, JUMP, 3 * JUMP], [1, 0.5, 0]))
        if not checks[-1].ok:
            flags.append("command_jump")
        idle = float((m.speed < IDLE_SPEED).mean())
        checks.append(graded("Time in motion", idle, [IDLE_SHARE / 2, IDLE_SHARE, 1], [1, 0.5, 0]))
        if not checks[-1].ok:
            flags.append("idle")
            text["idle"] = f"idle {idle * episode.duration_s:.1f} s"

        score = min(c.score for c in checks if c.score is not None)
        if {"failed_grasp", "no_grasp", "not_released"} & set(flags):
            score = min(score, 0.1)
        elif "regrasp" in flags:
            score = min(score, 0.4)
        return ModuleResult(
            score,
            flags,
            checks,
            text,
            {
                "jitter": round(m.jitter, 4),
                "jitter_limit": round(limit, 4),
                "max_command_jump": round(m.max_jump, 3),
                "idle_share": round(idle, 3),
                "grasps": len(m.holds),
                "pickups": len(m.carries),
                "hold_s": round(sum(b - a for a, b in m.holds) / episode.fps, 2),
                "grasp_check": "on" if grasp_task else "off: too few episodes hold an object",
            },
        )
