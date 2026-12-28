"""Physical board features independent of component pin connections.

Positions are board-centred millimetres seen from above, on both faces.
"""

import math
from dataclasses import dataclass

from ..geometry import Side
from ..net import Net
from .point import Point
from .region import Region, enclosed_area
from .route import CopperLayer
from .stackup import BoardIdentity, Stackup

# Corners in a row still enclose a rounding error.
_SMALLEST_PLANE_MM2 = 1e-6


@dataclass(frozen=True)
class ClearArea:
    """A named area that must stay free of copper on some or all layers."""

    name: str
    region: Region
    # Empty means every copper layer.
    layers: tuple[CopperLayer, ...] = ()

    def covers(self, layer: CopperLayer) -> bool:
        """Whether copper on ``layer`` must stay out of the area."""
        return not self.layers or layer in self.layers


@dataclass(frozen=True)
class MountingHole:
    """An unplated screw hole.

    ``keepout_diameter_mm`` is the circle that the screw head and washer may touch.
    No copper goes there, because a metal washer would short it. The circle is on top
    unless ``keepout_layers`` names other faces, such as both for a metal spacer.
    """

    reference: str
    center: Point
    diameter_mm: float
    keepout_diameter_mm: float | None = None
    keepout_layers: tuple[CopperLayer, ...] = (CopperLayer.TOP,)

    def __post_init__(self) -> None:
        """Reject a clear circle that would not reach past the hole."""
        if self.keepout_diameter_mm is not None and not (
            self.diameter_mm < self.keepout_diameter_mm < math.inf
        ):
            raise ValueError(f"{self.reference}: clear circle must be larger than hole")
        if not self.keepout_layers:
            raise ValueError(f"{self.reference}: clear circle needs a copper layer")


@dataclass(frozen=True)
class Label:
    """Silkscreen text. Rotation is counterclockwise as read from its own side."""

    text: str
    center: Point
    height_mm: float = 1.0
    width_mm: float = 0.2
    side: Side = Side.TOP
    rotation_degrees: float = 0.0


@dataclass(frozen=True)
class Line:
    """One straight silkscreen stroke."""

    start: Point
    end: Point
    width_mm: float = 0.2
    side: Side = Side.TOP


@dataclass(frozen=True)
class Plane[BoardNet: Net]:
    """Copper that fills a layer, or only ``polygon`` when one is given.

    A full plane stops ``inset_mm`` before the board edge; a polygon is drawn as
    declared. Where two planes of a layer overlap, the higher ``priority`` keeps
    the copper and the other one flows around it. Copper narrower than
    ``minimum_width_mm`` is left out, which opens the web between two close holes.
    """

    net: BoardNet
    layer: CopperLayer
    inset_mm: float = 1.0
    clearance_mm: float = 0.5
    minimum_width_mm: float = 0.25
    polygon: tuple[Point, ...] = ()
    priority: int = 0

    def __post_init__(self) -> None:
        """Reject an outline without area and a priority KiCad cannot store."""
        if self.polygon and (
            len(self.polygon) < 3 or len(set(self.polygon)) != len(self.polygon)
        ):
            raise ValueError("plane polygon needs at least three different corners")
        if self.polygon and enclosed_area(self.polygon) < _SMALLEST_PLANE_MM2:
            raise ValueError("plane polygon encloses no area")
        if self.priority < 0:
            raise ValueError("plane priority must not be negative")


@dataclass(frozen=True)
class Keepout:
    """A rectangle without any copper, such as the space around an antenna.

    ``area`` is (left, bottom, right, top). Without ``layers`` it applies to every
    copper layer.
    """

    name: str
    area: tuple[float, float, float, float]
    layers: tuple[CopperLayer, ...] = ()

    def __post_init__(self) -> None:
        """Reject an unnamed area and one whose sides are swapped."""
        if not self.name.strip():
            raise ValueError("keep-out needs a name")
        left, bottom, right, top = self.area
        if not (-math.inf < left < right < math.inf) or not (
            -math.inf < bottom < top < math.inf
        ):
            raise ValueError(f"{self.name}: area must be left, bottom, right, top")

    def region(self) -> Region:
        """The area as a centred rectangle."""
        left, bottom, right, top = self.area
        center = Point((left + right) / 2, (bottom + top) / 2)
        return Region(center, right - left, top - bottom, 0)


@dataclass(frozen=True)
class Fiducial:
    """A bare copper dot that the assembly machine's camera aligns to.

    The solder mask is open to ``mask_mm`` around the dot, and no other copper
    enters that ring, so the camera sees one round shape.
    """

    reference: str
    center: Point
    side: Side
    copper_mm: float = 1.0
    mask_mm: float = 2.0

    def __post_init__(self) -> None:
        """Reject a mark whose copper would not stand out from its surroundings."""
        if not 0 < self.copper_mm < self.mask_mm < math.inf:
            raise ValueError(f"{self.reference}: mask opening must surround the copper")

    def layer(self) -> CopperLayer:
        """The outer copper layer that carries the mark."""
        return CopperLayer.TOP if self.side is Side.TOP else CopperLayer.BOTTOM


@dataclass(frozen=True)
class BoardLayout[BoardNet: Net]:
    """Everything on a board that belongs to no component."""

    copper_layers: int = 2
    thickness_mm: float = 1.6
    minimum_clearance_mm: float | None = None
    minimum_track_width_mm: float | None = None
    edge_clearance_mm: float | None = None
    planes: tuple[Plane[BoardNet], ...] = ()
    holes: tuple[MountingHole, ...] = ()
    labels: tuple[Label, ...] = ()
    lines: tuple[Line, ...] = ()
    keepouts: tuple[Keepout, ...] = ()
    fiducials: tuple[Fiducial, ...] = ()
    stackup: Stackup | None = None
    identity: BoardIdentity | None = None

    def __post_init__(self) -> None:
        """Require names that identify each clear area on its own."""
        names = [area.name for area in self.clear_areas()]
        if len(set(names)) != len(names):
            raise ValueError("areas without copper need unique names")

    def clear_areas(self) -> tuple[ClearArea, ...]:
        """Every area without copper: declared ones, screw heads and fiducials."""
        return (
            *(
                ClearArea(keepout.name, keepout.region(), keepout.layers)
                for keepout in self.keepouts
            ),
            *(
                ClearArea(
                    f"{hole.reference} screw head",
                    Region.circle(hole.center, hole.keepout_diameter_mm),
                    hole.keepout_layers,
                )
                for hole in self.holes
                if hole.keepout_diameter_mm is not None
            ),
            *(
                ClearArea(
                    f"{mark.reference} aperture",
                    Region.circle(mark.center, mark.mask_mm),
                    (mark.layer(),),
                )
                for mark in self.fiducials
            ),
        )
