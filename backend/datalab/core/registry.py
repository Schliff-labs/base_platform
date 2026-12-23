"""The extension point. A module is any class with a `name` and `run(episode, ctx)`.

Drop a file into datalab/modules/, decorate the class with @register, and it
shows up in the CLI, the API and the UI.
"""

import hashlib
import importlib
import pkgutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any, Protocol

import numpy as np

from datalab.core.context import Context
from datalab.core.models import Episode, Segment


@dataclass
class Check:
    """One line in the episode inspector. A score below 0.5 means the check failed."""

    name: str
    score: float | None  # None: pass or fail only
    ok: bool


def graded(name: str, value: float, at: list[float], scores: list[float]) -> Check:
    """Maps a measurement to 0..1 by linear interpolation. Put the pass limit at score 0.5."""
    score = float(np.interp(value, at, scores))
    return Check(name, round(score, 2), score >= 0.5)


@dataclass
class ModuleResult:
    score: float | None = None  # None: this module has no quality verdict
    flags: list[str] = field(default_factory=list)
    checks: list[Check] = field(default_factory=list)
    flag_text: dict[str, str] = field(default_factory=dict)  # flag -> wording with an amount, "idle 4.2 s"
    details: dict[str, Any] = field(default_factory=dict)
    segments: list[Segment] | None = None  # None: leave existing segments alone


class Module(Protocol):
    name: str
    title: str  # shown in the pipeline strip
    stage: str  # qa | segment
    sources: tuple[str, ...]  # which episode sources it understands
    description: str

    def run(self, episode: Episode, ctx: Context) -> ModuleResult: ...


_modules: dict[str, Module] = {}


def register(cls):
    _modules[cls.name] = cls()
    return cls


def fingerprint(module: Module) -> tuple[str, dict[str, Any]]:
    """Which code and thresholds a result comes from: (short hash, {setting: value}).

    Read from the source files, so nobody has to remember to raise a version number.
    """
    own = sys.modules[type(module).__module__]
    helpers = [importlib.import_module(name) for name in _MEASURING]
    digest = hashlib.sha256()
    for source in [own, *helpers]:
        digest.update(Path(source.__file__).read_bytes())
    used = [own, *(v for v in vars(own).values() if isinstance(v, ModuleType) and v.__name__ in _MEASURING)]
    settings = {
        name: list(value) if isinstance(value, tuple) else value
        for source in used
        for name, value in vars(source).items()
        if name.isupper() and isinstance(value, (int, float, str, tuple))
    }
    return digest.hexdigest()[:12], settings


# Shared code that measurements depend on.
_MEASURING = [f"datalab.core.{n}" for n in ("context", "lerobot_io", "motion", "registry", "video")]


def modules() -> dict[str, Module]:
    import datalab.modules as package

    for info in pkgutil.iter_modules(package.__path__):
        importlib.import_module(f"{package.__name__}.{info.name}")
    return dict(_modules)
