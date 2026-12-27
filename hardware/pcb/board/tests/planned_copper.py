"""Measure declared copper without KiCad: what it joins, and what comes too close.

KiCad's rule check has the last word on the routed board. These tests find a broken
declaration in a second, and name the module it is in.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import combinations, pairwise
from math import dist

from pcb.board.board import Board
from pcb.board.tests.reading import placed_parts
from pcb.harness import (
    BoardComponent,
    Circuit,
    CopperLayer,
    Endpoint,
    Net,
    NetConnection,
    PadKind,
    Point,
    RouteStage,
    Side,
)

BOTH_SIDES = frozenset({CopperLayer.TOP, CopperLayer.BOTTOM})


@dataclass(frozen=True)
class Piece:
    """A straight track, or a via or pad, which has no length."""

    net: str
    layers: frozenset[CopperLayer]
    start: tuple[float, float]
    end: tuple[float, float]
    width_mm: float
    # The pin whose pad this is; a track or via has none.
    pin: Endpoint | None = None

    def gap_mm(self, other: "Piece") -> float:
        """Free space between two pieces, negative where they overlap."""
        between = _between(self.start, self.end, other.start, other.end)
        return between - (self.width_mm + other.width_mm) / 2


def pads_of[BoardNet: Net](circuit: Circuit[BoardNet]) -> dict[Endpoint, Piece]:
    """The pads of every connected pin, each as the largest circle inside it."""
    return {
        endpoint: piece
        for part in placed_parts(circuit)
        for endpoint, piece in _pads(part)
    }


def _pads(part: BoardComponent[StrEnum]) -> Iterable[tuple[Endpoint, Piece]]:
    pattern = part.definition.land_pattern
    if pattern is None:
        return
    for pad in pattern.contacts:
        connection = part.pins[pad.pin]
        if not isinstance(connection, NetConnection):
            continue
        at = part.pin_position(pad.pin)
        endpoint = part.endpoint(pad.pin)
        through = pad.kind is PadKind.THROUGH_HOLE
        yield (
            endpoint,
            Piece(
                connection.net.label,
                BOTH_SIDES if through else frozenset({_face(part)}),
                (at.x_mm, at.y_mm),
                (at.x_mm, at.y_mm),
                min(pad.width_mm, pad.height_mm),
                endpoint,
            ),
        )


def package_copper(board: Board) -> tuple[Piece, ...]:
    """The tracks and vias that the packages bring along, such as those of the eFuse."""
    pieces: list[Piece] = []
    for part in placed_parts(board):
        routing = part.definition.routing
        face = _face(part)
        for path in routing.paths:
            net = part.net(path.pin).label
            corners = [_place_of(part, point) for point in path.points]
            pieces.extend(
                Piece(net, frozenset({face}), start, end, path.width_mm)
                for start, end in pairwise(corners)
            )
            if path.via:
                pieces.append(_package_via(board, net, corners[-1]))
        pieces.extend(
            _package_via(board, part.net(via.pin).label, _place_of(part, via.center))
            for via in routing.vias
        )
    return tuple(pieces)


def _package_via(board: Board, net: str, at: tuple[float, float]) -> Piece:
    """A via of a package takes the size of the last rule area it stands in."""
    size = board.design_rules.routing.via_diameter_mm
    for area in board.design_rules.areas:
        left, bottom, right, top = area.area
        if left < at[0] < right and bottom < at[1] < top:
            size = area.via_diameter_mm
    return Piece(net, BOTH_SIDES, at, at, size)


def _place_of(part: BoardComponent[StrEnum], point: Point) -> tuple[float, float]:
    at = part.local_point(point.x_mm, point.y_mm)
    return at.x_mm, at.y_mm


def _face(part: BoardComponent[StrEnum]) -> CopperLayer:
    return CopperLayer.TOP if part.placement.side is Side.TOP else CopperLayer.BOTTOM


def pieces_of(stage: RouteStage, pads: dict[Endpoint, Piece]) -> tuple[Piece, ...]:
    """Every track and via of a stage, with pins replaced by the places of their pads."""

    def place(anchor: Endpoint | Point) -> tuple[float, float]:
        if isinstance(anchor, Endpoint):
            return pads[anchor].start
        return anchor.x_mm, anchor.y_mm

    links = [
        (link.net, (link.start, link.end), CopperLayer.TOP) for link in stage.links
    ]
    return (
        *(
            Piece(path.net.label, frozenset({path.layer}), start, end, path.width_mm)
            for path in stage.paths
            for start, end in pairwise(map(place, path.points))
        ),
        *(
            Piece(net.label, frozenset({layer}), place(ends[0]), place(ends[1]), 0.31)
            for net, ends, layer in links
        ),
        *(
            Piece(
                via.net.label,
                BOTH_SIDES,
                place(via.center),
                place(via.center),
                via.diameter_mm,
            )
            for via in stage.vias
        ),
    )


def too_close(pieces: Iterable[Piece], required_mm: float) -> set[tuple[str, str]]:
    """The pairs of nets with less free space than required on one side of the board."""
    return {
        (min(one.net, other.net), max(one.net, other.net))
        for one, other in combinations(pieces, 2)
        if one.net != other.net
        and one.layers & other.layers
        and one.gap_mm(other) < required_mm - 1e-6
    }


def separate_parts(net: str, pieces: Iterable[Piece]) -> int:
    """How many pieces of copper a net falls into: one if everything is joined."""
    groups: list[list[Piece]] = []
    for piece in (piece for piece in pieces if piece.net == net):
        joined = [
            group
            for group in groups
            if any(piece.layers & o.layers and piece.gap_mm(o) < 0 for o in group)
        ]
        groups = [group for group in groups if group not in joined]
        groups.append([piece, *(other for group in joined for other in group)])
    return len(groups)


type _Place = tuple[float, float]


def _between(a: _Place, b: _Place, c: _Place, d: _Place) -> float:
    """The distance between two straight lines."""
    if _side(a, b, c) * _side(a, b, d) < 0 and _side(c, d, a) * _side(c, d, b) < 0:
        return 0.0
    return min(
        _to_line(a, c, d), _to_line(b, c, d), _to_line(c, a, b), _to_line(d, a, b)
    )


def _side(a: _Place, b: _Place, point: _Place) -> float:
    return (b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0])


def _to_line(point: _Place, a: _Place, b: _Place) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    along = 0.0
    if length:
        along = ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / length
        along = min(max(along, 0.0), 1.0)
    return dist(point, (a[0] + along * dx, a[1] + along * dy))


def with_a_via_on_another_net(stage: RouteStage) -> RouteStage:
    """A fault for the tests to find."""
    first, *others = stage.vias
    other = next(via.net for via in others if via.net is not first.net)
    return replace(stage, vias=(replace(first, net=other), *others))
