"""What holds for every chip and passive, whatever its package looks like."""

import unittest
from collections.abc import Iterator
from dataclasses import replace
from enum import StrEnum
from importlib import import_module
from itertools import combinations
from pathlib import Path
from typing import cast

import pcbnew

from pcb.components.capacitors.capacitor_100_nanofarad import CAP_100N_DEFINITION
from pcb.components.chip_land import COURTYARD_MARGIN_MM
from pcb.components.gpio_expanders.gpio_expander_8_bit import TCA9554_DEFINITION
from pcb.components.hall_sensors.hall_sensor import HALL_SENSOR_DEFINITION
from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    ComponentDefinition,
    Courtyard,
    Net,
    NoConnect,
    Placement,
)
from pcb.harness.base.pcbnew.render.board import render_board
from shared.components import COMPONENTS, HALL_SENSOR
from shared.dimensions import HALL_BYPASS_OFFSET_MM

type Definition = ComponentDefinition[StrEnum]

FOLDERS = (
    *("capacitors", "fuses", "gpio_expanders", "hall_sensors", "leds"),
    *("level_shifters", "power", "resistors", "transistors", "tvs_diodes"),
)
# A Hall sensor and its capacitor form one cell and stand closer than other parts; see
# `BodyKind.SENSOR_CELL` in `shared.dimensions.layout_model`.
SENSOR_MARGIN_MM = 0.15
# PCBWay's narrowest strip of green mask between two openings: pcbway.com/capabilities.html,
# read on 2026-12-29.
NARROWEST_MASK_MM = 0.10
# Makers let a body grow by less than this, and no part here has pins above or below it.
LARGEST_SPREAD_MM = 0.5
MICROMETRE = 0.001


class Nets(Net):
    GROUND = "GND"


def definitions() -> Iterator[Definition]:
    """Every definition in the folders of chips and passives, once."""
    root = Path(__file__).parent
    seen = set[str]()
    for folder in FOLDERS:
        for path in sorted((root / folder).glob("*.py")):
            if path.stem == "__init__" or path.stem.endswith("_test"):
                continue
            module = import_module(f"pcb.components.{folder}.{path.stem}")
            for value in cast(dict[str, object], vars(module)).values():
                if isinstance(value, ComponentDefinition):
                    definition = cast(Definition, value)
                    if definition.product.key not in seen:
                        seen.add(definition.product.key)
                        yield definition


def faults(definition: Definition, margin_mm: float) -> list[str]:
    """Where the largest part is short of room, and a body that lies the wrong way."""
    width_mm, length_mm, _ = COMPONENTS[definition.product.key].require_envelope_mm()
    yard = definition.courtyard
    found = [
        f"{axis} room {round(room_mm, 3)}"
        for axis, room_mm in (
            ("x", (yard.width_mm - width_mm) / 2),
            ("y", (yard.height_mm - length_mm) / 2),
        )
        if room_mm < margin_mm - MICROMETRE
    ]
    if length_mm - definition.product.body_mm[1] > LARGEST_SPREAD_MM + MICROMETRE:
        found.append("body turned")
    return found


def bare_gaps(definition: Definition) -> set[frozenset[str]]:
    """The pairs of pads with too little solder mask between them, as KiCad has it."""
    circuit = Circuit(Nets, outline=BoardOutline(40, 40))
    pins = dict.fromkeys(definition.pin_type, NoConnect("only the mask is looked at"))
    circuit.place(
        BoardComponent[StrEnum],
        reference="U1",
        definition=definition,
        placement=Placement(0, 0),
        purpose="mask between the pads",
        pins={**pins, next(iter(definition.pin_type)): Nets.GROUND},
    )
    (footprint,) = render_board(circuit).GetFootprints()
    pads = [pad for pad in footprint.Pads() if pad.IsOnLayer(pcbnew.F_Mask)]
    return {
        frozenset({first.GetNumber(), second.GetNumber()})
        for first, second in combinations(pads, 2)
        if _opening(first).Collide(
            _opening(second), pcbnew.FromMM(NARROWEST_MASK_MM - MICROMETRE)
        )
    }


def _opening(pad: pcbnew.PAD) -> pcbnew.SHAPE_POLY_SET:
    """The hole in the solder mask over a pad."""
    shape = pcbnew.SHAPE_POLY_SET()
    pad.TransformShapeToPolygon(
        shape,
        pcbnew.F_Mask,
        pad.GetSolderMaskExpansion(pcbnew.F_Mask),
        pcbnew.FromMM(MICROMETRE),
        pcbnew.ERROR_INSIDE,
    )
    return shape


class ChipPackagesTest(unittest.TestCase):
    def test_every_folder_has_its_definitions(self) -> None:
        found = tuple(definitions())
        files = {
            path.stem
            for folder in FOLDERS
            for path in (Path(__file__).parent / folder).glob("*.py")
            if path.stem not in ("__init__", "chip_capacitor", "chip_resistor")
            and not path.stem.endswith("_test")
        }
        self.assertEqual(len(found), len(files))

    def test_the_largest_part_keeps_its_room(self) -> None:
        """The shared layout keeps parts 0.5 mm apart; half of that belongs to each."""
        for definition in definitions():
            key = definition.product.key
            margin_mm = (
                SENSOR_MARGIN_MM if key == HALL_SENSOR.key else COURTYARD_MARGIN_MM
            )
            with self.subTest(part=key):
                self.assertEqual(faults(definition, margin_mm), [])

    def test_a_sensor_and_its_capacitor_fit_their_cell(self) -> None:
        sensor = HALL_SENSOR_DEFINITION.courtyard.height_mm / 2
        capacitor = CAP_100N_DEFINITION.courtyard.height_mm / 2
        self.assertLessEqual(sensor + capacitor, abs(HALL_BYPASS_OFFSET_MM[1]))

    def test_too_little_room_and_a_turned_body_are_found(self) -> None:
        """The largest expander measures 6.60 x 5.10 mm, with its length along Y."""
        expander = cast(Definition, TCA9554_DEFINITION)
        turned = replace(expander.product, body_mm=(5.0, 4.4, 1.2))
        for changed, expected in (
            (expander, []),
            (replace(expander, courtyard=Courtyard(7.8, 5.5)), ["y room 0.2"]),
            (
                replace(expander, courtyard=Courtyard(7.0, 5.6), land_pattern=None),
                ["x room 0.2"],
            ),
            (replace(expander, product=turned), ["body turned"]),
        ):
            with self.subTest(expected=expected):
                self.assertEqual(faults(changed, COURTYARD_MARGIN_MM), expected)

    def test_solder_mask_stays_between_the_pads(self) -> None:
        for definition in definitions():
            with self.subTest(part=definition.product.key):
                self.assertEqual(bare_gaps(definition), set())

    def test_a_wide_opening_leaves_no_mask(self) -> None:
        """The expander's pads are 0.20 apart, so 0.06 on each side is too much."""
        expander = cast(Definition, TCA9554_DEFINITION)
        land = expander.land_pattern
        assert land is not None
        pads = tuple(replace(pad, solder_mask_margin_mm=0.06) for pad in land.pads)
        wide = replace(expander, land_pattern=replace(land, pads=pads))
        self.assertEqual(
            bare_gaps(wide),
            {frozenset({str(pin), str(pin + 1)}) for pin in range(1, 16) if pin != 8},
        )
