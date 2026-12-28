"""Plain data describing how an existing electrical net should become copper."""

import math
from dataclasses import dataclass

from ...connections import Endpoint
from ...net import Net
from ..point import Point
from ..route import CopperLayer, Via


@dataclass(frozen=True)
class CopperPath:
    """An intentional path through named pins and board-centred waypoints."""

    net: Net
    points: tuple[Endpoint | Point, ...]
    layer: CopperLayer = CopperLayer.TOP
    width_mm: float = 0.31

    def __post_init__(self) -> None:
        if (
            len(self.points) < 2
            or not math.isfinite(self.width_mm)
            or self.width_mm <= 0
        ):
            raise ValueError("copper path needs endpoints and a positive width")


@dataclass(frozen=True)
class DirectLink:
    """Join two pins at the same height by one straight track on the face they share."""

    net: Net
    start: Endpoint
    end: Endpoint


@dataclass(frozen=True)
class RouteStage:
    paths: tuple[CopperPath, ...] = ()
    vias: tuple[Via[Net], ...] = ()
    links: tuple[DirectLink, ...] = ()


@dataclass(frozen=True)
class RoutingPlan:
    """The declared copper of a board, in the order in which it is laid.

    Every pad of a power net first gets a stub and a via to its plane, except on the
    excluded parts.
    """

    power_nets: tuple[Net, ...] = ()
    power_exclusions: tuple[str, ...] = ()
    stages: tuple[RouteStage, ...] = ()
