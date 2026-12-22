"""The extension point. A module is any class with a `name` and `run(episode, ctx)`.

Drop a file into datalab/modules/, decorate the class with @register, and it
shows up in the CLI, the API and the UI.
"""

import importlib
import pkgutil
from dataclasses import dataclass, field
from typing import Any, Protocol

from datalab.core.context import Context
from datalab.core.models import Episode, Segment


@dataclass
class ModuleResult:
    score: float | None = None  # None: this module has no quality verdict
    flags: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)
    segments: list[Segment] | None = None  # None: leave existing segments alone


class Module(Protocol):
    name: str
    stage: str  # qa | segment
    sources: tuple[str, ...]  # which episode sources it understands
    description: str

    def run(self, episode: Episode, ctx: Context) -> ModuleResult: ...


_modules: dict[str, Module] = {}


def register(cls):
    _modules[cls.name] = cls()
    return cls


def modules() -> dict[str, Module]:
    import datalab.modules as package

    for info in pkgutil.iter_modules(package.__path__):
        importlib.import_module(f"{package.__name__}.{info.name}")
    return dict(_modules)
