"""Lay exact copper only where it keeps its distance from everything around it.

Escape stubs, package paths and declared paths have fixed geometry: no search
moves them aside. Two of them that meet used to become a rule violation far from
its cause, so each is compared with the copper on the board before it is added.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Unpack

import pcbnew

from ...component import ComponentDefinition
from ..outline import BoardOutline
from ..render.route import LAYER_IDS
from . import copper
from .paths import DRILL_KEEPOUT_MM
from .rules import Box, CopperRules, item_box
from .settings import RoutingSettings
from .width import courtyard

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

    @property
    def identity(self) -> str:
        return self.item.m_Uuid.AsString()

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


@dataclass(frozen=True)
class _Doubt:
    """A conflict that vanishes if one of its optional vias is removed."""

    message: str
    vias: frozenset[str]


class ExactCopper:
    """Adds stubs, vias and declared paths, and names both items of a conflict."""

    def __init__(
        self,
        board: pcbnew.BOARD,
        rules: CopperRules,
        packages: Mapping[str, ComponentDefinition[StrEnum]],
        outline: BoardOutline,
        optional_via_nets: frozenset[str] = frozenset(),
    ) -> None:
        self._board = board
        self._rules = rules
        self._outline = outline
        self._optional_via_nets = optional_via_nets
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
        self._pads = tuple(
            self._pad(footprint, pad)
            for footprint in footprints.values()
            for pad in footprint.Pads()
        )
        self._tracks: list[_Placed] = []
        self._names: dict[str, str] = {}
        self._doubts: list[_Doubt] = []

    def _require_package_gaps(self) -> None:
        """Reject an area that undercuts the rule of a package it touches.

        The package's rule wins in KiCad, but a path search only knows the area's
        gap and would lay copper that KiCad's check then rejects.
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

    def settle(self) -> None:
        """Reject the conflicts whose optional vias are all still on the board."""
        present = {track.m_Uuid.AsString() for track in self._board.GetTracks()}
        self._reject(doubt.message for doubt in self._doubts if doubt.vias <= present)

    @staticmethod
    def _reject(conflicts: Iterable[str]) -> None:
        if messages := tuple(conflicts):
            raise ValueError("copper conflict: " + "; ".join(messages))

    def _add(self, name: str, item: pcbnew.PCB_TRACK) -> None:
        new = self._describe(item, f"{name} ({item.GetNetname()})")
        self._read_tracks()
        certain: list[str] = []
        for old in (*self._pads, *self._tracks):
            message = self._conflict(new, old)
            if message is None:
                continue
            optional = frozenset(
                each.identity for each in (new, old) if self._is_optional(each)
            )
            if optional:
                self._doubts.append(_Doubt(message, optional))
            else:
                certain.append(message)
        self._reject(certain)
        self._board.Add(item)
        self._names[new.identity] = new.name
        self._tracks.append(new)

    def _is_optional(self, copper: _Placed) -> bool:
        return (
            isinstance(copper.item, pcbnew.PCB_VIA)
            and copper.item.GetNetname() in self._optional_via_nets
        )

    def _read_tracks(self) -> None:
        """Take up copper that a path search has added in the meantime."""
        tracks = tuple(self._board.GetTracks())
        if len(tracks) != len(self._tracks):
            self._tracks = [self._describe(track) for track in tracks]

    def _describe(self, item: pcbnew.PCB_TRACK, name: str | None = None) -> _Placed:
        if name is None:
            name = self._names.get(item.m_Uuid.AsString())
        if name is None:
            kind = "via" if isinstance(item, pcbnew.PCB_VIA) else "track"
            name = f"routed {kind} ({item.GetNetname()})"
        return _Placed(item, name, item_box(item), item.GetNetCode())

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
        reach = max(self._rules.board.clearance_mm, DRILL_KEEPOUT_MM)
        if _gap(new.box, old.box) >= pcbnew.FromMM(reach):
            return None
        for layer in LAYER_IDS.values():
            if not new.item.IsOnLayer(layer):
                continue
            if old.bare_hole and isinstance(old.item, pcbnew.PAD):
                shape, required = old.item.GetEffectiveHoleShape(), DRILL_KEEPOUT_MM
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
