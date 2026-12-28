"""Circuit design limits and the KiCad rules for the board, its areas and packages.

KiCad applies the last rule that matches, so the file runs from the general to
the particular: the board, then the named areas in the order they are declared,
then the packages.
"""

import json
import math
import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import cast

from ..circuit import Circuit
from ..component import BoardComponent
from ..geometry import Side
from ..net import Net
from .ignored_checks import switch_on_checks
from .outline import BoardOutline
from .routing.settings import RoutingSettings


@dataclass(frozen=True)
class RuleArea:
    """A named rectangle where copper may be finer than on the rest of the board.

    ``area`` is (left, bottom, right, top) in board millimetres. The area's rules
    hold for copper that lies wholly inside it, and for the gap between two such
    items. Copper that crosses the border keeps the board's rules over its whole
    length, so a narrow track cannot leave the area. Where areas overlap, the one
    declared last wins.
    """

    name: str
    area: tuple[float, float, float, float]
    track_width_mm: float
    clearance_mm: float
    via_diameter_mm: float
    via_drill_mm: float

    def __post_init__(self) -> None:
        # KiCad reads a lone A or B as "the item's own zone", and * as a wildcard.
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 _-]+", self.name):
            raise ValueError("rule area needs a plain name of two or more letters")
        left, bottom, right, top = self.area
        if (
            not all(math.isfinite(value) for value in self.area)
            or left >= right
            or bottom >= top
        ):
            raise ValueError("rule area must be a finite, ordered rectangle")
        # The settings type owns the checks on widths, gaps and via rings.
        RoutingSettings(
            self.track_width_mm,
            self.clearance_mm,
            self.via_diameter_mm,
            self.via_drill_mm,
        )

    @property
    def via_ring_mm(self) -> float:
        return (self.via_diameter_mm - self.via_drill_mm) / 2

    def require_on(self, outline: BoardOutline) -> None:
        """Reject an area that reaches past the board.

        Its rules would silently miss the copper they were meant for, most likely
        because the area was given in coordinates of another origin.
        """
        left, bottom, right, top = self.area
        if (
            max(-left, right) > outline.width_mm / 2
            or max(-bottom, top) > outline.height_mm / 2
        ):
            raise ValueError(f"rule area {self.name} reaches past the board edge")


@dataclass(frozen=True)
class DesignRules:
    routing: RoutingSettings
    hole_clearance_mm: float = 0.25
    hole_to_hole_mm: float = 0.25
    minimum_drill_mm: float = 0.2
    process_track_width_mm: float = 0.127
    process_clearance_mm: float = 0.152
    process_annular_ring_mm: float = 0.13
    areas: tuple[RuleArea, ...] = ()

    def __post_init__(self) -> None:
        if any(
            not math.isfinite(value) or value <= 0
            for value in (
                self.hole_clearance_mm,
                self.hole_to_hole_mm,
                self.minimum_drill_mm,
                self.process_track_width_mm,
                self.process_clearance_mm,
                self.process_annular_ring_mm,
            )
        ):
            raise ValueError("design limits must be finite and positive")
        if (
            self.routing.track_width_mm < self.process_track_width_mm
            or self.routing.clearance_mm < self.process_clearance_mm
        ):
            raise ValueError("routing violates declared process floors")
        if (
            self.routing.via_drill_mm < self.minimum_drill_mm
            or (self.routing.via_diameter_mm - self.routing.via_drill_mm) / 2
            < self.process_annular_ring_mm
        ):
            raise ValueError("via violates declared drill or annular ring floor")
        if len({area.name for area in self.areas}) != len(self.areas):
            raise ValueError("rule area names must be unique")
        for area in self.areas:
            self._validate_area(area)

    def _validate_area(self, area: RuleArea) -> None:
        """An area may relax the board's rules, but never below the process floors."""
        if (
            area.track_width_mm < self.process_track_width_mm
            or area.clearance_mm < self.process_clearance_mm
            or area.via_drill_mm < self.minimum_drill_mm
            or round(area.via_ring_mm, 6) < self.process_annular_ring_mm
        ):
            raise ValueError(f"rule area {area.name} violates declared process floors")
        if (
            area.track_width_mm > self.routing.track_width_mm
            or area.clearance_mm > self.routing.clearance_mm
            or area.via_diameter_mm > self.routing.via_diameter_mm
            or area.via_drill_mm > self.routing.via_drill_mm
        ):
            raise ValueError(f"rule area {area.name} is stricter than the board")

    def minimums[BoardNet: Net](
        self, circuit: Circuit[BoardNet]
    ) -> tuple[float, float]:
        """The smallest gap and track width allowed anywhere on this board."""
        local = (self.routing, *self.areas)
        clearance = min(rule.clearance_mm for rule in local)
        width = min(rule.track_width_mm for rule in local)
        for placed in circuit.components():
            part = cast(BoardComponent[StrEnum], placed)
            exception = part.definition.routing.clearance
            if exception is not None:
                clearance = min(clearance, exception.clearance_mm)
                width = min(width, exception.track_width_mm)
        return clearance, width


def _via_constraints(diameter_mm: float, drill_mm: float) -> str:
    ring_mm = round((diameter_mm - drill_mm) / 2, 4)
    return (
        f"  (constraint via_diameter (min {diameter_mm}mm))\n"
        f"  (constraint hole_size (min {drill_mm}mm))\n"
        f"  (constraint annular_width (min {ring_mm}mm)))"
    )


def _area_rules(rules: DesignRules) -> tuple[str, ...]:
    """Relax the board's limits for copper that lies wholly inside a named area."""
    if not rules.areas:
        return ()
    lines = [
        '(rule "Board via size"',
        "  (condition \"A.Type == 'Via'\")",
        _via_constraints(rules.routing.via_diameter_mm, rules.routing.via_drill_mm),
    ]
    for area in rules.areas:
        inside = f"A.enclosedByArea('{area.name}')"
        lines.extend(
            (
                f'(rule "{area.name} clearance"',
                f"  (condition \"{inside} && B.enclosedByArea('{area.name}')\")",
                f"  (constraint clearance (min {area.clearance_mm}mm)))",
                f'(rule "{area.name} track width"',
                f"  (condition \"A.Type == 'Track' && {inside}\")",
                f"  (constraint track_width (min {area.track_width_mm}mm)))",
                f'(rule "{area.name} via size"',
                f"  (condition \"A.Type == 'Via' && {inside}\")",
                _via_constraints(area.via_diameter_mm, area.via_drill_mm),
            )
        )
    return tuple(lines)


def write_rules[BoardNet: Net](
    circuit: Circuit[BoardNet], rules: DesignRules, directory: Path, name: str
) -> None:
    """Write the rules beside the saved project, and draw the areas they name.

    A rule that names an area does nothing until the board holds a zone of that
    name, so both are written here.
    """
    if rules.areas:
        from .render.rule_area import draw_rule_areas

        draw_rule_areas(circuit, rules.areas, directory / f"{name}.kicad_pcb")
    parts = tuple(cast(BoardComponent[StrEnum], part) for part in circuit.components())
    exceptions = tuple(
        part for part in parts if part.definition.routing.clearance is not None
    )
    minimum_clearance, minimum_width = rules.minimums(circuit)
    vias = (rules.routing, *rules.areas)
    custom = [
        "(version 1)",
        '(rule "Board clearance"',
        f"  (constraint clearance (min {rules.routing.clearance_mm}mm)))",
        '(rule "Board track width"',
        "  (condition \"A.Type == 'Track'\")",
        f"  (constraint track_width (min {rules.routing.track_width_mm}mm)))",
        *_area_rules(rules),
    ]
    for part in exceptions:
        exception = part.definition.routing.clearance
        assert exception is not None
        if (
            exception.clearance_mm < rules.process_clearance_mm
            or exception.track_width_mm < rules.process_track_width_mm
        ):
            raise ValueError("package clearance violates declared process floors")
        ref = part.reference
        layer = "B.Cu" if part.placement.side is Side.BOTTOM else "F.Cu"

        def near(item: str, ref: str = ref) -> str:
            return f"{item}.memberOfFootprint('{ref}') || (({item}.Type == 'Track' || {item}.Type == 'Via') && {item}.intersectsCourtyard('{ref}'))"

        custom.extend(
            (
                f'(rule "{ref} fine-pitch clearance"',
                f'  (layer "{layer}")',
                f'  (condition "{near("A")} || {near("B")}")',
                f"  (constraint clearance (min {exception.clearance_mm}mm)))",
                f'(rule "{ref} escape track width"',
                f'  (layer "{layer}")',
                f"  (condition \"A.Type == 'Track' && A.intersectsCourtyard('{ref}')\")",
                f"  (constraint track_width (min {exception.track_width_mm}mm)))",
            )
        )
    path = directory / f"{name}.kicad_pro"
    project = cast(dict[str, object], json.loads(path.read_text()))
    settings = cast(
        dict[str, object], cast(dict[str, object], project["board"])["design_settings"]
    )
    limits = cast(dict[str, object], settings["rules"])
    limits.update(
        {
            "min_clearance": minimum_clearance,
            "min_track_width": minimum_width,
            # A joint between two pieces of copper must be as wide as a track.
            "min_connection": minimum_width,
            "min_copper_edge_clearance": rules.routing.edge_clearance_mm,
            "min_hole_clearance": rules.hole_clearance_mm,
            "min_hole_to_hole": rules.hole_to_hole_mm,
            "min_through_hole_diameter": min(rule.via_drill_mm for rule in vias),
            "min_via_annular_width": round(
                min(rule.via_diameter_mm - rule.via_drill_mm for rule in vias) / 2, 4
            ),
            "min_via_diameter": min(rule.via_diameter_mm for rule in vias),
        }
    )
    settings["drc_exclusions"] = []
    switch_on_checks(settings)
    net_settings = cast(dict[str, object], project["net_settings"])
    for netclass in cast(list[dict[str, object]], net_settings["classes"]):
        netclass.update(
            {
                "clearance": rules.routing.clearance_mm,
                "track_width": rules.routing.track_width_mm,
            }
        )
    path.write_text(json.dumps(project, indent=2) + "\n")
    (directory / f"{name}.kicad_dru").write_text("\n".join((*custom, "")))
