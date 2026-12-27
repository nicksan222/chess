"""Every chip resistor: its purchased part, its value, its pins and its land."""

import re
import unittest
from dataclasses import dataclass, replace
from pathlib import Path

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

type Span = tuple[float, float]


class Nets(Net):
    SIGNAL = "SIGNAL"
    GROUND = "GND"


@dataclass(frozen=True)
class DrawnLand:
    """A land as its drawing gives it, each size from smallest to largest, in mm."""

    gap: Span
    pad_length: Span
    pad_width: Span
    overall: Span


# UNI-ROYAL chip resistor sheet V.9, p8 section 11.3, sizes A, B, C and D.
UNIROYAL_0603 = DrawnLand((0.85, 0.95), (0.6, 0.7), (0.75, 0.85), (2.05, 2.15))
UNIROYAL_0805 = DrawnLand((0.9, 1.1), (0.9, 1.1), (1.2, 1.4), (2.9, 3.1))
UNIROYAL_1206 = DrawnLand((1.9, 2.1), (1.0, 1.2), (1.5, 1.7), (4.1, 4.3))
# Yageo chip resistor mounting V.10 (2018-02-13), p4 Table 1; no tolerance is given, and
# the overall length is two pads and the gap.
YAGEO_0603 = DrawnLand((0.8, 0.8), (0.9, 0.9), (0.8, 0.8), (2.6, 2.6))

RESISTORS: tuple[tuple[type[ChipResistor], str, float, float, DrawnLand], ...] = (
    (Resistor33Ohm, "0603WAF330JT5E", 33, 1, UNIROYAL_0603),
    (Resistor56Ohm, "0603WAF560JT5E", 56, 1, UNIROYAL_0603),
    (Resistor220Ohm, "0805W8F2200T5E", 220, 1, UNIROYAL_0805),
    (Resistor1Kilohm, "0603WAF1001T5E", 1_000, 1, UNIROYAL_0603),
    (Resistor1Kilohm1206, "1206W4F1001T5E", 1_000, 1, UNIROYAL_1206),
    (Resistor1Point3Kilohm, "RC0603FR-071K3L", 1_300, 1, YAGEO_0603),
    (Resistor5Point1Kilohm, "0603WAF5101T5E", 5_100, 1, UNIROYAL_0603),
    (Resistor10Kilohm, "0603WAF1002T5E", 10_000, 1, UNIROYAL_0603),
    (PrecisionResistor13Kilohm, "RT0603BRD0713KL", 13_000, 0.1, YAGEO_0603),
    (Resistor24Kilohm, "0603WAF2402T5E", 24_000, 1, UNIROYAL_0603),
    (Resistor43Kilohm, "0603WAF4302T5E", 43_000, 1, UNIROYAL_0603),
    (Resistor47Kilohm, "0603WAF4702T5E", 47_000, 1, UNIROYAL_0603),
    (PrecisionResistor47Kilohm, "RT0603BRD0747KL", 47_000, 0.1, YAGEO_0603),
    (Resistor100Kilohm, "0603WAF1003T5E", 100_000, 1, UNIROYAL_0603),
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

    UNI-ROYAL: three digits and a power of ten, where J stands for a tenth. Yageo: the
    letter K takes the place of the decimal point, as in 1K3.
    """
    if code := re.fullmatch(r"\d{4}W[A-Z0-9]F(\d{3})([0-9J])T5E", part_number):
        digits, power = code.groups()
        return int(digits) * 10.0 ** (-1 if power == "J" else int(power))
    code = re.fullmatch(r"R[CT]0603[BF]R[-D]07(\d+)K(\d*)L", part_number)
    assert code is not None, part_number
    return round(float(f"{code[1]}.{code[2] or 0}") * 1000, 6)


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
                self.assertEqual(set(pads), {"1", "2"})
                left, right = pads["1"], pads["2"]
                self.assertEqual((left.net, right.net), ("SIGNAL", "GND"))
                self.assertEqual((left.y_mm, right.y_mm), (0, 0))
                self.assertEqual(left.x_mm, -right.x_mm)
                self.assertEqual(
                    {left.shape, right.shape},
                    {PadShape.RECTANGLE},
                )
                length, width = left.width_mm, left.height_mm
                self.assertEqual((right.width_mm, right.height_mm), (length, width))
                pitch = right.x_mm - left.x_mm
                for size, (smallest, largest) in (
                    (pitch - length, drawn.gap),
                    (length, drawn.pad_length),
                    (width, drawn.pad_width),
                    (pitch + length, drawn.overall),
                ):
                    self.assertGreaterEqual(round(size, 4), smallest)
                    self.assertLessEqual(round(size, 4), largest)

    def test_a_part_without_a_reviewed_land_is_rejected(self) -> None:
        for change in ({"manufacturer": "Another maker"}, {"package": "2512"}):
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(ValueError, "RES_1K: no reviewed land"),
            ):
                chip_resistor_definition(replace(RES_1K, **change))
