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
from pcb.components.resistors.precision_resistor_5_1_kilohm import (
    PrecisionResistor5Point1Kilohm,
)
from pcb.components.resistors.precision_resistor_18_kilohm import (
    PrecisionResistor18Kilohm,
)
from pcb.components.resistors.resistor_1_kilohm import Resistor1Kilohm
from pcb.components.resistors.resistor_1_kilohm_1206 import Resistor1Kilohm1206
from pcb.components.resistors.resistor_1_ohm_1206 import Resistor1Ohm1206
from pcb.components.resistors.resistor_5_1_kilohm import Resistor5Point1Kilohm
from pcb.components.resistors.resistor_10_kilohm import Resistor10Kilohm
from pcb.components.resistors.resistor_24_kilohm import Resistor24Kilohm
from pcb.components.resistors.resistor_27_kilohm import Resistor27Kilohm
from pcb.components.resistors.resistor_33_ohm import Resistor33Ohm
from pcb.components.resistors.resistor_43_kilohm import Resistor43Kilohm
from pcb.components.resistors.resistor_47_kilohm import Resistor47Kilohm
from pcb.components.resistors.resistor_56_ohm import Resistor56Ohm
from pcb.components.resistors.resistor_100_kilohm import Resistor100Kilohm
from pcb.components.resistors.resistor_220_ohm import Resistor220Ohm
from pcb.components.resistors.resistor_330_ohm import Resistor330Ohm
from pcb.components.resistors.resistor_470_kilohm import Resistor470Kilohm
from pcb.harness import BoardOutline, Circuit, Net, PadShape, PinRole, Placement
from pcb.harness.components.resistor import ResistorPin
from shared.components import COMPONENTS, RES_1K


class Nets(Net):
    SIGNAL = "SIGNAL"
    GROUND = "GND"


# Yageo "Chip resistors mounting" V.10 (2018-02-13), p4 Table 1, sizes B, C, D and A; no
# tolerance is given.
YAGEO_0603 = DrawnLand((0.8, 0.8), (0.9, 0.9), (0.8, 0.8), (2.6, 2.6))
YAGEO_1206 = DrawnLand((2.2, 2.2), (1.0, 1.0), (1.5, 1.5), (4.2, 4.2))
# Vishay 20043 (2021-09-08), p9 "Solder pad dimensions", reflow soldering, sizes G, Y, X
# and Z.
VISHAY_1206 = DrawnLand((1.5, 1.5), (1.05, 1.05), (1.8, 1.8), (3.6, 3.6))

RESISTORS: tuple[tuple[type[ChipResistor], str, float, float, DrawnLand], ...] = (
    (Resistor1Ohm1206, "CRCW12061R00FKEAHP", 1, 1, VISHAY_1206),
    (Resistor33Ohm, "RC0603FR-0733RL", 33, 1, YAGEO_0603),
    (Resistor56Ohm, "RC0603FR-0756RL", 56, 1, YAGEO_0603),
    (Resistor220Ohm, "RC1206FR-07220RL", 220, 1, YAGEO_1206),
    (Resistor330Ohm, "RC0603FR-07330RL", 330, 1, YAGEO_0603),
    (Resistor1Kilohm, "RC0603FR-071KL", 1_000, 1, YAGEO_0603),
    (Resistor1Kilohm1206, "RC1206FR-7W1KL", 1_000, 1, YAGEO_1206),
    (Resistor5Point1Kilohm, "RC0603FR-075K1L", 5_100, 1, YAGEO_0603),
    (PrecisionResistor5Point1Kilohm, "RT0603BRD075K1L", 5_100, 0.1, YAGEO_0603),
    (Resistor10Kilohm, "RC0603FR-0710KL", 10_000, 1, YAGEO_0603),
    (PrecisionResistor18Kilohm, "RT0603BRD0718KL", 18_000, 0.1, YAGEO_0603),
    (Resistor24Kilohm, "RC0603FR-0724KL", 24_000, 1, YAGEO_0603),
    (Resistor27Kilohm, "RC0603FR-0727KL", 27_000, 1, YAGEO_0603),
    (Resistor43Kilohm, "RC0603FR-0743KL", 43_000, 1, YAGEO_0603),
    (Resistor47Kilohm, "RC0603FR-0747KL", 47_000, 1, YAGEO_0603),
    (Resistor100Kilohm, "RC0603FR-07100KL", 100_000, 1, YAGEO_0603),
    (Resistor470Kilohm, "RC0603FR-07470KL", 470_000, 1, YAGEO_0603),
)

# What the parts of 1206 size may carry up to 70 C. Yageo RC_L V.12 (2022-08-02), p5 and p6
# Table 2, where 7W in the order code stands for twice the standard power (p2). Vishay
# 20043 (2021-09-08), p1.
RATED_WATTS = {
    "CRCW12061R00FKEAHP": 0.75,
    "RC1206FR-07220RL": 0.25,
    "RC1206FR-7W1KL": 0.5,
}
# The same for their named substitutes. ROHM's sheet of the ESR series; W4 in the order code of
# UNI-ROYAL stands for a quarter of a watt.
SUBSTITUTE_WATTS = {"ESR18EZPF1001": 0.5, "1206W4F2200T5E": 0.25}
# Tolerance in per cent of a substitute that is weaker than the ordered part. The board stands
# a broken and a bridged 1 ohm (`board/tests/wrong_supply_test.py`), so half the power (Yageo SR
# V.14, p3 Table 1) does no harm there.
WEAKER_SUBSTITUTES = {"SR1206JR-7W1RL": 5}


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


# Where each maker writes the tolerance and the value into the order code.
ORDER_CODES = (
    # Yageo RC_L V.12 and SR V.14, p2. In front of the value stands 07 for the reel, or 7W for
    # twice the usual power.
    r"(?:AC|RC|RT|SR)(?:0603|1206)(?P<tolerance>[BFJ])R[-D](?:07|7W)(?P<value>\d+[RK]\d*)L",
    r"CRCW1206(?P<value>\d+[RK]\d*)(?P<tolerance>F)KEAHP",  # Vishay.
    r"(?:0603WA|1206W4)(?P<tolerance>F)(?P<value>\d{3}[\dJ])T5E",  # UNI-ROYAL.
    r"ERJ-3EK(?P<tolerance>F)(?P<value>\d{2}[\dR]\d)V",  # Panasonic, thick film.
    r"ERA-3AE(?P<tolerance>B)(?P<value>\d{3})V",  # Panasonic, thin film.
    r"ESR18EZP(?P<tolerance>F)(?P<value>\d{4})",  # ROHM.
    r"PTFR0603(?P<tolerance>B)(?P<value>\d+K\d+)P9",  # RESI.
)
PERCENT = {"B": 0.1, "F": 1, "J": 5}


def read_part_number(part_number: str) -> tuple[float, float]:
    """The ohms and the tolerance in per cent. A code that is not known here fails."""
    codes = (re.fullmatch(pattern, part_number) for pattern in ORDER_CODES)
    code = next(filter(None, codes), None)
    assert code is not None, f"{part_number} cannot be read"
    return ohms_in(code["value"]), PERCENT[code["tolerance"]]


def ohms_in(value: str) -> float:
    """A letter takes the place of the decimal point: 33R is 33 ohm and 1K3 is 1.3 kohm.

    Without one, the last digit is a power of ten: 1301 is 1.3 kohm and 133 is 13 kohm.
    UNI-ROYAL writes a J for a tenth: 330J is 33 ohm.
    """
    if "R" in value:
        return float(value.replace("R", "."))
    if "K" in value:
        return float(value.replace("K", ".") + "e3")
    return float(f"{value[:-1]}e{value[-1].replace('J', '-1')}")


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
                self.assertEqual(resistor.tolerance_percent, tolerance)
                self.assertEqual(read_part_number(part_number), (ohms, tolerance))
                self.assertEqual(
                    resistor.definition.pin_roles,
                    dict.fromkeys(ResistorPin, PinRole.PASSIVE),
                )

    def test_every_named_substitute_can_replace_the_ordered_part(self) -> None:
        for kind, ordered, ohms, tolerance, _ in RESISTORS:
            for text in COMPONENTS[kind.DEFINITION.product.key].sourcing.substitutes:
                maker, part_number, *_ = text.split()
                if maker not in ("any", "never"):
                    with self.subTest(substitute=text):
                        value = read_part_number(part_number)
                        if percent := WEAKER_SUBSTITUTES.get(part_number):
                            self.assertEqual(value, (ohms, percent))
                            self.assertIn(f"{percent} %", text)
                            continue
                        self.assertEqual(value, (ohms, tolerance))
                        if least := RATED_WATTS.get(ordered):
                            self.assertGreaterEqual(
                                SUBSTITUTE_WATTS[part_number], least
                            )

    def test_the_contract_states_the_power_of_each_large_resistor(self) -> None:
        stated = {
            product.part_number: float(rating[1])
            for product in (kind.DEFINITION.product for kind, *_ in RESISTORS)
            if (rating := re.search(r" ([\d.]+) W ", product.description))
        }
        self.assertEqual(stated, RATED_WATTS)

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
