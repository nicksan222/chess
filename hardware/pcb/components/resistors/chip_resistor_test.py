"""Every chip resistor: its purchased part, its value, its pins and its land."""

import re
import unittest
from dataclasses import replace
from pathlib import Path

from pcb.components.drawn_land import DrawnLand
from pcb.components.native_part import native_pads
from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from pcb.components.resistors.precision_resistor_13_kilohm import (
    PrecisionResistor13Kilohm,
)
from pcb.components.resistors.precision_resistor_47_kilohm import (
    PrecisionResistor47Kilohm,
)
from pcb.components.resistors.resistor_1_3_kilohm import Resistor1Point3Kilohm
from pcb.components.resistors.resistor_1_kilohm import Resistor1Kilohm
from pcb.components.resistors.resistor_1_kilohm_1206 import Resistor1Kilohm1206
from pcb.components.resistors.resistor_5_1_kilohm import Resistor5Point1Kilohm
from pcb.components.resistors.resistor_10_kilohm import Resistor10Kilohm
from pcb.components.resistors.resistor_24_kilohm import Resistor24Kilohm
from pcb.components.resistors.resistor_33_ohm import Resistor33Ohm
from pcb.components.resistors.resistor_43_kilohm import Resistor43Kilohm
from pcb.components.resistors.resistor_47_kilohm import Resistor47Kilohm
from pcb.components.resistors.resistor_56_ohm import Resistor56Ohm
from pcb.components.resistors.resistor_100_kilohm import Resistor100Kilohm
from pcb.components.resistors.resistor_220_ohm import Resistor220Ohm
from pcb.harness import BoardOutline, Circuit, Net, PadShape, PinRole, Placement
from pcb.harness.components.resistor import ResistorPin
from shared.components import RES_1K


class Nets(Net):
    SIGNAL = "SIGNAL"
    GROUND = "GND"


# Yageo "Chip resistors mounting" V.10 (2018-02-13), p4 Table 1, sizes B, C, D and A; no
# tolerance is given.
YAGEO_0603 = DrawnLand((0.8, 0.8), (0.9, 0.9), (0.8, 0.8), (2.6, 2.6))
YAGEO_1206 = DrawnLand((2.2, 2.2), (1.0, 1.0), (1.5, 1.5), (4.2, 4.2))

RESISTORS: tuple[tuple[type[ChipResistor], str, float, float, DrawnLand], ...] = (
    (Resistor33Ohm, "RC0603FR-0733RL", 33, 1, YAGEO_0603),
    (Resistor56Ohm, "RC0603FR-0756RL", 56, 1, YAGEO_0603),
    (Resistor220Ohm, "RC1206FR-07220RL", 220, 1, YAGEO_1206),
    (Resistor1Kilohm, "RC0603FR-071KL", 1_000, 1, YAGEO_0603),
    (Resistor1Kilohm1206, "RC1206FR-071KL", 1_000, 1, YAGEO_1206),
    (Resistor1Point3Kilohm, "RC0603FR-071K3L", 1_300, 1, YAGEO_0603),
    (Resistor5Point1Kilohm, "RC0603FR-075K1L", 5_100, 1, YAGEO_0603),
    (Resistor10Kilohm, "RC0603FR-0710KL", 10_000, 1, YAGEO_0603),
    (PrecisionResistor13Kilohm, "RT0603BRD0713KL", 13_000, 0.1, YAGEO_0603),
    (Resistor24Kilohm, "RC0603FR-0724KL", 24_000, 1, YAGEO_0603),
    (Resistor43Kilohm, "RC0603FR-0743KL", 43_000, 1, YAGEO_0603),
    (Resistor47Kilohm, "RC0603FR-0747KL", 47_000, 1, YAGEO_0603),
    (PrecisionResistor47Kilohm, "RT0603BRD0747KL", 47_000, 0.1, YAGEO_0603),
    (Resistor100Kilohm, "RC0603FR-07100KL", 100_000, 1, YAGEO_0603),
)


def place(kind: type[ChipResistor]) -> tuple[Circuit[Nets], ChipResistor]:
    circuit = Circuit(Nets, outline=BoardOutline(20, 20))
    return circuit, circuit.place(
        kind,
        reference="R9",
        placement=Placement(0, 0),
        purpose="component contract check",
        terminal_a=Nets.SIGNAL,
        terminal_b=Nets.GROUND,
    )


def ohms_in_part_number(part_number: str) -> float:
    """The value that the maker writes into the order code.

    The letter takes the place of the decimal point: 33R is 33 ohm and 1K3 is 1.3 kohm.
    """
    code = re.fullmatch(r"R[CT](?:0603|1206)[BF]R[-D]07(\d+)([RK])(\d*)L", part_number)
    assert code is not None, part_number
    unit = {"R": 1, "K": 1000}[code[2]]
    return round(float(f"{code[1]}.{code[3] or 0}") * unit, 6)


class ChipResistorTest(unittest.TestCase):
    def test_the_table_names_every_resistor_file(self) -> None:
        files = {
            path.stem
            for path in Path(__file__).parent.glob("*resistor_*.py")
            if not path.stem.endswith("_test")
        }
        self.assertEqual(
            files, {kind.__module__.rsplit(".", 1)[1] for kind, *_ in RESISTORS}
        )

    def test_the_purchased_part_has_the_declared_value(self) -> None:
        for kind, part_number, ohms, tolerance, _ in RESISTORS:
            with self.subTest(part=part_number):
                _, resistor = place(kind)
                self.assertEqual(resistor.definition.product.part_number, part_number)
                self.assertEqual(resistor.resistance_ohms, ohms)
                self.assertEqual(ohms_in_part_number(part_number), ohms)
                self.assertEqual(resistor.tolerance_percent, tolerance)
                self.assertEqual(
                    resistor.definition.pin_roles,
                    dict.fromkeys(ResistorPin, PinRole.PASSIVE),
                )

    def test_the_value_drives_the_simulation(self) -> None:
        for kind, part_number, ohms, *_ in RESISTORS:
            with self.subTest(part=part_number):
                circuit, _ = place(kind)
                amperes = -3.3 / ohms
                with circuit.check(
                    "nominal", ground=Nets.GROUND, purpose="Ohm's law"
                ) as check:
                    supply = check.dc_supply("V1", Nets.SIGNAL, Nets.GROUND, volts=3.3)
                    check.source_current(
                        supply,
                        between=(1.001 * amperes, 0.999 * amperes),
                        because="3.3 V across the resistor drives this current",
                    )
                self.assertAlmostEqual(
                    circuit.run("nominal")["result_board_0"] / amperes, 1, places=4
                )

    def test_the_native_land_is_the_one_in_the_makers_drawing(self) -> None:
        for kind, part_number, _, _, drawn in RESISTORS:
            with self.subTest(part=part_number):
                pads = native_pads(place(kind)[0])
                self.assertEqual(drawn.misfits(pads), [])
                self.assertEqual(
                    [(pads[pin].net, pads[pin].shape) for pin in ("1", "2")],
                    [("SIGNAL", PadShape.RECTANGLE), ("GND", PadShape.RECTANGLE)],
                )

    def test_a_part_without_a_reviewed_land_is_rejected(self) -> None:
        for change in ({"manufacturer": "Another maker"}, {"package": "2512"}):
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(ValueError, "RES_1K: no reviewed land"),
            ):
                chip_resistor_definition(replace(RES_1K, **change))
