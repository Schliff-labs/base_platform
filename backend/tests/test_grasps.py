"""Grasp checks on hand-drawn gripper signals. The cases come from the first real SO-101 demos."""

from types import SimpleNamespace

import numpy as np
import pytest

from datalab.core.models import Episode
from datalab.modules.qa_motion import QaMotion
from datalab.modules.segment_grasp import SegmentGrasp

FPS = 30


def signals(command, held, arm):
    """`held` are the (start, end) seconds in which an object keeps the jaws at 8 of 30 units."""
    t = np.arange(10 * FPS) / FPS
    command = np.interp(t, *zip(*command))
    grip = command.copy()
    for a, b in held:
        inside = (t >= a) & (t < b)
        grip[inside] = np.maximum(command[inside], 8)
    pan = np.interp(t, *zip(*arm))
    pan = np.convolve(np.pad(pan, 7, mode="edge"), np.ones(15) / 15, mode="valid")
    return SimpleNamespace(state=np.stack([pan, grip], 1), action=np.stack([pan, command], 1), gripper=1)


SWEEP = [(0, 0), (3, 40), (4, 40), (7, -40), (8, -40), (10, 0)]
GOOD = signals(
    [(0, 0), (1, 30), (3.2, 30), (3.4, 0), (7.5, 0), (7.7, 30), (9, 30), (9.2, 0)], [(3.3, 7.6)], SWEEP
)
CASES = {
    "clean": GOOD,
    "not_released": signals([(0, 0), (1, 30), (3.2, 30), (3.4, 0)], [(3.3, 10)], SWEEP),
    "no_grasp": signals([(0, 0)], [], SWEEP),
    "failed_grasp": signals([(0, 0), (1, 30), (3.2, 30), (3.4, 0)], [], SWEEP),
    # Grips, opens a little for half a second, grips again, all before the arm lifts.
    "adjusted": signals(
        [
            (0, 0),
            (1, 30),
            (2.9, 30),
            (3, 0),
            (3.6, 0),
            (3.7, 17),
            (4.1, 17),
            (4.2, 0),
            (7.5, 0),
            (7.7, 30),
            (9, 0),
        ],
        [(2.95, 3.65), (4.15, 7.6)],
        [(0, 0), (2.5, 40), (4.6, 40), (7, -40), (8, -40), (10, 0)],
    ),
    # Lets go halfway to the box and picks the object up again.
    "regrasp": signals(
        [
            (0, 0),
            (1, 30),
            (3.2, 30),
            (3.4, 0),
            (5.2, 0),
            (5.3, 30),
            (5.8, 30),
            (5.9, 0),
            (7.5, 0),
            (7.7, 30),
            (9, 0),
        ],
        [(3.3, 5.25), (5.85, 7.6)],
        SWEEP,
    ),
}


def judge(name):
    # Three clean neighbours, so that holding something is clearly part of the task.
    recorded = [CASES[name], GOOD, GOOD, GOOD]
    episodes = [
        Episode(id=i, dataset_id=1, index=i, n_frames=10 * FPS, fps=FPS, duration_s=10) for i in range(4)
    ]
    low = np.array([-40.0, 0.0])
    ctx = SimpleNamespace(
        signals=lambda ep: recorded[ep.id],
        joint_range=lambda: (low, np.array([80.0, 30.0])),
        population=lambda key, measure: {ep.id: measure(ep) for ep in episodes},
    )
    return QaMotion().run(episodes[0], ctx), SegmentGrasp().run(episodes[0], ctx)


@pytest.mark.parametrize("name", CASES)
def test_grasp_flags(name):
    qa, _ = judge(name)
    assert qa.flags == ([] if name in ("clean", "adjusted") else [name])


def test_an_object_that_is_never_released_gets_no_place_or_release_label():
    _, drafted = judge("not_released")
    assert [s.label for s in drafted.segments] == ["reach", "grasp", "move"]
    assert drafted.segments[-1].t_end == 10
