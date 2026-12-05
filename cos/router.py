"""Data-class routing between agents.

The Lead agent hands work to specialists and to coding agents. Each lane
declares which data classes it may receive. A handoff whose class is not on
the lane's list is refused, and so is a handoff with no class or an unknown
class: unclassified means refused, never "probably fine".

Classify first, then route. Never strip the label to make something fit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, FrozenSet

CLASSES = ("public", "internal", "client", "sensitive")


class RouteRefused(Exception):
    pass


@dataclass(frozen=True)
class Lane:
    name: str
    accepts: FrozenSet[str]


@dataclass(frozen=True)
class Handoff:
    task: str
    data_class: str
    to: str


@dataclass
class Router:
    lanes: Dict[str, Lane] = field(default_factory=dict)

    def add(self, name: str, *accepts: str) -> None:
        unknown = set(accepts) - set(CLASSES)
        if unknown:
            raise ValueError(f"unknown classes {sorted(unknown)}")
        self.lanes[name] = Lane(name, frozenset(accepts))

    def route(self, handoff: Handoff) -> Lane:
        lane = self.lanes.get(handoff.to)
        if lane is None:
            raise RouteRefused(f"no lane named {handoff.to!r}")
        if handoff.data_class not in CLASSES:
            raise RouteRefused(f"unclassified or unknown class {handoff.data_class!r}")
        if handoff.data_class not in lane.accepts:
            raise RouteRefused(f"{lane.name} does not take {handoff.data_class} data")
        return lane
