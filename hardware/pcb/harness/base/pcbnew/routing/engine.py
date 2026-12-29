"""Lay declared paths and supply stubs; no board references, net names or lookups."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise
from typing import cast

import pcbnew

from ...circuit import Circuit
from ...component import BoardComponent, ComponentDefinition
from ...connections import Endpoint
from ...net import Net
from ..design_rules import RuleArea
from ..escape import PackageRouting
from ..outline import BoardOutline
from ..point import Point
from ..render.route import LAYER_IDS
from ..render.units import native_point
from .copper import pad_face
from .definition import CopperPath
from .exact_copper import ExactCopper
from .rules import CopperRules
from .settings import RoutingSettings

# From one via to the next in a row of supply vias.
_POWER_VIA_PITCH_MM = 1.2


@dataclass(frozen=True)
class RoutingContext:
    board: pcbnew.BOARD
    nets_by_name: Mapping[str, pcbnew.NETINFO_ITEM]
    pads_by_endpoint: Mapping[Endpoint, pcbnew.PAD]
    packages: Mapping[str, ComponentDefinition[StrEnum]]
    outline: BoardOutline
    net_type: type[Net]
    rules: CopperRules
    copper: ExactCopper


def context(
    circuit: Circuit[Net],
    board: pcbnew.BOARD,
    settings: RoutingSettings,
    areas: tuple[RuleArea, ...] = (),
) -> RoutingContext:
    if circuit.outline is None:
        raise ValueError("routing needs an outline")
    packages = {
        part.reference: cast(BoardComponent[StrEnum], part).definition
        for part in circuit.components()
    }
    pads: dict[Endpoint, pcbnew.PAD] = {}
    for footprint in board.GetFootprints():
        if footprint.GetReference() not in packages:
            continue
        for pad in footprint.Pads():
            # A bare peg hole and a paste opening have no copper to route to.
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH or pad.IsAperturePad():
                continue
            pattern = packages[footprint.GetReference()].land_pattern
            if pattern is None:
                raise ValueError("routing needs a land pattern")
            number = next(
                str(land.pin)
                for land in pattern.pads
                if (land.number or str(land.pin)) == pad.GetNumber()
            )
            pads[Endpoint(footprint.GetReference(), number)] = pad
    rules = CopperRules.on_page(settings, areas, circuit.outline)
    return RoutingContext(
        board,
        {net.GetNetname(): net for net in board.GetNetsByName().values()},
        pads,
        packages,
        circuit.outline,
        circuit.net_type,
        rules,
        ExactCopper(board, rules, packages, circuit.outline),
    )


def apply_paths(ctx: RoutingContext, paths: Sequence[CopperPath]) -> None:
    for path in paths:
        if type(path.net) is not ctx.net_type:
            raise ValueError("copper path must use the circuit's net enum")
        points = [_path_point(ctx, path, anchor) for anchor in path.points]
        for start, end in pairwise(points):
            ctx.copper.trace(
                "declared path",
                ctx.nets_by_name[path.net.label],
                start,
                end,
                layer=LAYER_IDS[path.layer],
                width=path.width_mm,
            )


def _path_point(
    ctx: RoutingContext, path: CopperPath, anchor: Endpoint | Point
) -> pcbnew.VECTOR2I:
    if isinstance(anchor, Point):
        return native_point(anchor, ctx.outline)
    pad = ctx.pads_by_endpoint[anchor]
    if pad.GetNetname() != path.net.label:
        raise ValueError(
            f"{anchor.reference}/{anchor.pin}: path would change the pin's net"
        )
    if pad_face(pad) not in (None, LAYER_IDS[path.layer]):
        raise ValueError(
            f"{anchor.reference}/{anchor.pin}: path on {path.layer} "
            f"cannot touch a pad on the other face"
        )
    return pad.GetPosition()


def fanout_power(
    ctx: RoutingContext, rail_names: frozenset[str], excluded_references: frozenset[str]
) -> None:
    """Give every rail pad a short stub and a via to its plane, on its own face."""
    for module in ctx.board.GetFootprints():
        # Board-owned exact copper can replace automatic package fanout.
        if module.GetReference() in excluded_references:
            continue
        for pad in module.Pads():
            if (
                pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD
                or pad.GetNetname() not in rail_names
            ):
                continue
            package = ctx.packages[module.GetReference()].routing
            pattern = ctx.packages[module.GetReference()].land_pattern
            assert pattern is not None
            logical_pin = next(
                land.pin
                for land in pattern.pads
                if land.physical_number == pad.GetNumber()
            )
            if any(path.pin == logical_pin for path in package.paths):
                continue
            if package.power_via_count > 1:
                _fan_into_row(ctx, pad, package)
            else:
                _fan_into_via(ctx, pad, package)


def _fan_into_via(
    ctx: RoutingContext, pad: pcbnew.PAD, package: PackageRouting
) -> None:
    escaped, via = _power_via(ctx, pad, package)
    _power_stub(ctx, pad, package, (pad.GetPosition(), escaped))
    ctx.copper.via(f"power via of {_name(pad)}", pad.GetNet(), escaped, via)


def _fan_into_row(
    ctx: RoutingContext, pad: pcbnew.PAD, package: PackageRouting
) -> None:
    """A wide stub into a row of vias across the escape direction."""
    at = pad.GetPosition()
    escaped, _ = _power_via(ctx, pad, package)
    pitch = pcbnew.FromMM(_POWER_VIA_PITCH_MM)
    across_x = escaped.y != at.y
    span = (package.power_via_count - 1) // 2
    row = [
        pcbnew.VECTOR2I(
            escaped.x + (step * pitch if across_x else 0),
            escaped.y + (0 if across_x else step * pitch),
        )
        for step in range(-span, span + 1)
    ]
    for ends in ((at, escaped), (row[0], row[-1])):
        _power_stub(ctx, pad, package, ends)
    for point in row:
        sizes = ctx.rules.for_via(point)
        ctx.copper.via(f"power via of {_name(pad)}", pad.GetNet(), point, sizes)


def _power_stub(
    ctx: RoutingContext,
    pad: pcbnew.PAD,
    package: PackageRouting,
    ends: tuple[pcbnew.VECTOR2I, pcbnew.VECTOR2I],
) -> None:
    ctx.copper.trace(
        f"power stub of {_name(pad)}",
        pad.GetNet(),
        *ends,
        layer=pad_face(pad) or pcbnew.F_Cu,
        width=package.power_width_mm,
    )


def _name(pad: pcbnew.PAD) -> str:
    return f"{pad.GetParentFootprint().GetReference()}/{pad.GetNumber()}"


def _power_via(
    ctx: RoutingContext, pad: pcbnew.PAD, package: PackageRouting
) -> tuple[pcbnew.VECTOR2I, RoutingSettings]:
    """Where a straight stub from a pad ends, and the sizes of the via there.

    The stub runs along one axis, away from the package centre, and far enough
    that the via never enters the pad's mask.
    """
    at, centre = pad.GetPosition(), pad.GetParentFootprint().GetPosition()
    dx, dy = at.x - centre.x, at.y - centre.y
    horizontal = package.power_axis.is_horizontal(dx, dy)
    declared_mm = package.power_distance(pad.GetNumber())
    half_mm = _half_extent_mm(pad, horizontal=horizontal)

    def end(via_diameter_mm: float) -> pcbnew.VECTOR2I:
        distance = pcbnew.FromMM(
            max(declared_mm, half_mm + (via_diameter_mm / 2 + 0.2))
        )
        if horizontal:
            return pcbnew.VECTOR2I(at.x + (distance if dx >= 0 else -distance), at.y)
        return pcbnew.VECTOR2I(at.x, at.y + (distance if dy >= 0 else -distance))

    return ctx.rules.settle_via(end)


def _half_extent_mm(pad: pcbnew.PAD, *, horizontal: bool) -> float:
    """Half of the length that a stub along one axis of the board needs to leave a pad.

    This is the pad's extent as it lies on the board. The size it has in its package
    counts as well: the copper of a finished board depends on it and must not move.
    """
    size, turn = pad.GetSize(), math.radians(pad.GetOrientationDegrees())
    along, across = pcbnew.ToMM(size.x), pcbnew.ToMM(size.y)
    if not horizontal:
        along, across = across, along
    turned = along * abs(math.cos(turn)) + across * abs(math.sin(turn))
    return max(along, turned) / 2
