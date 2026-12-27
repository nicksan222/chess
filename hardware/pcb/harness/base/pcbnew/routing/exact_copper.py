"""Lay exact copper only where it keeps its distance from everything around it.

All copper has a fixed place that somebody declared, and nothing moves it aside. KiCad's
rule check would name two pieces that meet by their place on the board. Comparing each
piece before it is added names the two declarations instead.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Unpack

import pcbnew

from ...component import ComponentDefinition
from ..outline import BoardOutline
from ..render.route import LAYER_IDS
from . import copper
from .rules import Box, CopperRules, item_box
from .settings import RoutingSettings
from .width import courtyard

# From a hole without copper to the copper of any net.
_HOLE_GAP_MM = 0.25
# KiCad forgives this much, so a gap that is exact on paper passes both checks.
_TOLERANCE = pcbnew.FromMM(0.0005)


@dataclass(frozen=True)
class _FinePitch:
    """A package whose own rule replaces the board's gap around it, on its face."""

    reference: str
    layer: int
    courtyard: Box
    gap_mm: float


@dataclass(frozen=True)
class _Placed:
    """One piece of copper and the facts that decide the gap to it."""

    item: pcbnew.PAD | pcbnew.PCB_TRACK
    name: str
    box: Box
    net: int
    reference: str | None = None
    bare_hole: bool = False

    def is_near(self, package: _FinePitch) -> bool:
        if self.reference is not None:
            return self.reference == package.reference
        return _gap(self.box, package.courtyard) <= 0


def _gap(first: Box, second: Box) -> int:
    """The larger axis distance between two boxes; negative where they overlap."""
    return max(
        first[0] - second[2],
        second[0] - first[2],
        first[1] - second[3],
        second[1] - first[3],
    )


class ExactCopper:
    """Adds stubs, vias and declared paths, and names both items of a conflict."""

    def __init__(
        self,
        board: pcbnew.BOARD,
        rules: CopperRules,
        packages: Mapping[str, ComponentDefinition[StrEnum]],
        outline: BoardOutline,
    ) -> None:
        self._board = board
        self._rules = rules
        self._outline = outline
        footprints = {each.GetReference(): each for each in board.GetFootprints()}
        # In the order in which the rule file lists them: the last match wins.
        self._fine_pitch = tuple(
            _FinePitch(
                reference,
                pcbnew.B_Cu if footprints[reference].IsFlipped() else pcbnew.F_Cu,
                courtyard(footprints[reference]),
                definition.routing.clearance.clearance_mm,
            )
            for reference, definition in packages.items()
            if definition.routing.clearance is not None
        )
        self._require_package_gaps()
        self._placed = [
            self._pad(footprint, pad)
            for footprint in footprints.values()
            for pad in footprint.Pads()
        ]

    def _require_package_gaps(self) -> None:
        """Reject an area that undercuts the rule of a package it touches.

        The package's rule wins in KiCad, so the area would promise a gap that does
        not hold there.
        """
        for area in self._rules.areas:
            gap_mm = area.settings.clearance_mm
            for package in self._fine_pitch:
                if gap_mm < package.gap_mm and _gap(area.box, package.courtyard) <= 0:
                    raise ValueError(
                        f"a rule area allows a gap of {gap_mm} mm at "
                        f"{package.reference}, whose own rule needs {package.gap_mm} mm"
                    )

    def trace(
        self,
        name: str,
        net: pcbnew.NETINFO_ITEM,
        start: pcbnew.VECTOR2I,
        end: pcbnew.VECTOR2I,
        **style: Unpack[copper.TraceStyle],
    ) -> None:
        """Add one straight track, called `name` in an error."""
        if start != end:
            self._add(name, copper.new_trace(self._board, net, start, end, **style))

    def via(
        self,
        name: str,
        net: pcbnew.NETINFO_ITEM,
        at: pcbnew.VECTOR2I,
        sizes: RoutingSettings,
    ) -> None:
        """Add one through via of the given sizes, called `name` in an error."""
        via = copper.new_via(
            self._board, net, at, sizes.via_diameter_mm, sizes.via_drill_mm
        )
        self._add(name, via)

    def _add(self, name: str, item: pcbnew.PCB_TRACK) -> None:
        name = f"{name} ({item.GetNetname()})"
        new = _Placed(item, name, item_box(item), item.GetNetCode())
        conflicts = [
            message for old in self._placed if (message := self._conflict(new, old))
        ]
        if conflicts:
            raise ValueError("copper conflict: " + "; ".join(conflicts))
        self._board.Add(item)
        self._placed.append(new)

    @staticmethod
    def _pad(footprint: pcbnew.FOOTPRINT, pad: pcbnew.PAD) -> _Placed:
        reference = footprint.GetReference()
        bare_hole = pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
        name = (
            f"{reference} hole"
            if bare_hole
            else f"{reference}/{pad.GetNumber()} pad ({pad.GetNetname() or 'no net'})"
        )
        return _Placed(pad, name, item_box(pad), pad.GetNetCode(), reference, bare_hole)

    def _required_mm(self, new: _Placed, old: _Placed, layer: int) -> float:
        """The gap KiCad's rules ask for on one layer, in the rule file's order."""
        for package in reversed(self._fine_pitch):
            if package.layer == layer and (
                new.is_near(package) or old.is_near(package)
            ):
                return package.gap_mm
        return self._rules.gap_mm(new.box, old.box)

    def _conflict(self, new: _Placed, old: _Placed) -> str | None:
        if new.net == old.net:
            return None
        # No rule asks for more than the board's own gap.
        reach = max(self._rules.board.clearance_mm, _HOLE_GAP_MM)
        if _gap(new.box, old.box) >= pcbnew.FromMM(reach):
            return None
        for layer in LAYER_IDS.values():
            if not new.item.IsOnLayer(layer):
                continue
            if old.bare_hole and isinstance(old.item, pcbnew.PAD):
                shape, required = old.item.GetEffectiveHoleShape(), _HOLE_GAP_MM
            elif old.item.IsOnLayer(layer):
                shape = old.item.GetEffectiveShape(layer)
                required = self._required_mm(new, old, layer)
            else:
                continue
            drawn = new.item.GetEffectiveShape(layer)
            if drawn.Collide(shape, pcbnew.FromMM(required) - _TOLERANCE):
                gap = 0 if drawn.Collide(shape, 0) else drawn.GetClearance(shape)
                return (
                    f"{new.name} and {old.name} are {pcbnew.ToMM(gap):.3f} mm apart "
                    f"at {self._where(new.item)}, {required} mm needed"
                )
        return None

    def _where(self, item: pcbnew.PCB_TRACK | pcbnew.PAD) -> str:
        at = item.GetPosition()
        x = pcbnew.ToMM(at.x) - self._outline.width_mm / 2
        y = self._outline.height_mm / 2 - pcbnew.ToMM(at.y)
        return f"({x:.2f}, {y:.2f})"
