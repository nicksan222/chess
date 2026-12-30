"""Every ceramic capacitor: its purchased part, its value, its pins and its land."""

import math
import re
import unittest
from dataclasses import replace
from pathlib import Path

from pcb.components.capacitors.capacitor_1_nanofarad import Capacitor1Nanofarad
from pcb.components.capacitors.capacitor_3_3_nanofarad import (
    Capacitor3Point3Nanofarad,
)
from pcb.components.capacitors.capacitor_4_7_microfarad import (
    Capacitor4Point7Microfarad,
)
from pcb.components.capacitors.capacitor_10_microfarad import Capacitor10Microfarad
from pcb.components.capacitors.capacitor_10_nanofarad import Capacitor10Nanofarad
from pcb.components.capacitors.capacitor_100_nanofarad import Capacitor100Nanofarad
from pcb.components.capacitors.chip_capacitor import (
    ChipCapacitor,
    chip_capacitor_definition,
)
from pcb.components.drawn_land import DrawnLand
from pcb.components.native_part import native_pads
from pcb.harness import BoardOutline, Circuit, Net, PadShape, PinRole, Placement
from pcb.harness.components.capacitor import CapacitorPin
from shared.components import CAP_100N, COMPONENTS


class Nets(Net):
    SIGNAL = "SIGNAL"
    GROUND = "GND"


# Yageo MLCC general data V.25 (2020-03-04), p11 Table 10, reflow, first 0603 row: gap
# B, pad length C, pad width D and overall length A.
YAGEO_0603 = DrawnLand((0.55, 0.85), (0.65, 0.95), (0.75, 1.05), (2.15, 2.45))
# Samsung MLCC product manual, section 5-4, reflow: a, b, c and a+2b, in the rows of the
# chips' own tolerances, +-0.20 and +-0.15 mm.
SAMSUNG_0805_THICK = DrawnLand((0.83, 0.93), (0.91, 1.01), (1.35, 1.45), (2.65, 2.95))
SAMSUNG_0805 = DrawnLand((0.81, 0.91), (0.9, 1.0), (1.3, 1.4), (2.61, 2.91))

CAPACITORS: tuple[tuple[type[ChipCapacitor], str, float, float, DrawnLand], ...] = (
    (Capacitor1Nanofarad, "CC0603KRX7R9BB102", 1e-9, 50, YAGEO_0603),
    (Capacitor3Point3Nanofarad, "CC0603KRX7R9BB332", 3.3e-9, 50, YAGEO_0603),
    (Capacitor10Nanofarad, "CC0603KRX7R9BB103", 10e-9, 50, YAGEO_0603),
    (Capacitor100Nanofarad, "CC0603KRX7R9BB104", 100e-9, 50, YAGEO_0603),
    (Capacitor4Point7Microfarad, "CL21A475KAQNNNE", 4.7e-6, 25, SAMSUNG_0805),
    (Capacitor10Microfarad, "CL21A106KAYNNNE", 10e-6, 25, SAMSUNG_0805_THICK),
)


def place(kind: type[ChipCapacitor]) -> tuple[Circuit[Nets], ChipCapacitor]:
    circuit = Circuit(Nets, outline=BoardOutline(20, 20))
    return circuit, circuit.place(
        kind,
        reference="C9",
        placement=Placement(0, 0),
        purpose="component contract check",
        terminal_a=Nets.SIGNAL,
        terminal_b=Nets.GROUND,
    )


# Where each maker writes the value and the voltage into the order code. The K after the
# value or the size stands for 10 %.
ORDER_CODES = (
    r"CC0603KRX7R(?P<volts>9)BB(?P<value>\d{3})",  # Yageo.
    r"CL(?:10B|21A)(?P<value>\d{3})K(?P<volts>[AB])\w{5}",  # Samsung.
    r"C2012X5R(?P<volts>1E)(?P<value>\d{3})K125AB",  # TDK.
    r"GRM21BR6(?P<volts>1E)(?P<value>\d{3})KA73L",  # Murata, where R6 stands for X5R.
    r"(?P<volts>T)MK212BBJ(?P<value>\d{3})KG-T",  # Taiyo Yuden, where BJ stands for X5R.
    r"0603B(?P<value>\d{3})K(?P<volts>500)[CN]T",  # Walsin and Fenghua.
)
VOLTS = {"9": 50, "A": 25, "B": 50, "1E": 25, "T": 25, "500": 50}


def read_part_number(part_number: str) -> tuple[float, float]:
    """The farads and the volts. A code that is not known here fails.

    The value is two digits and a power of ten, in picofarads: 475 is 4.7 uF.
    """
    codes = (re.fullmatch(pattern, part_number) for pattern in ORDER_CODES)
    code = next(filter(None, codes), None)
    assert code is not None, f"{part_number} cannot be read"
    digits, power = code["value"][:2], int(code["value"][2])
    return float(f"{digits}e{power - 12}"), VOLTS[code["volts"]]


class ChipCapacitorTest(unittest.TestCase):
    def test_the_table_names_every_ceramic_capacitor_file(self) -> None:
        files = {
            path.stem
            for path in Path(__file__).parent.glob("capacitor_*.py")
            if not path.stem.endswith("_test")
        }
        self.assertEqual(
            files, {kind.__module__.rsplit(".", 1)[1] for kind, *_ in CAPACITORS}
        )

    def test_the_purchased_part_has_the_declared_value(self) -> None:
        for kind, part_number, farads, volts, _ in CAPACITORS:
            with self.subTest(part=part_number):
                _, capacitor = place(kind)
                self.assertEqual(capacitor.definition.product.part_number, part_number)
                self.assertEqual(capacitor.capacitance_farads, farads)
                self.assertEqual(capacitor.rated_volts, volts)
                self.assertEqual(read_part_number(part_number), (farads, volts))
                self.assertEqual(
                    capacitor.definition.pin_roles,
                    dict.fromkeys(CapacitorPin, PinRole.PASSIVE),
                )

    def test_every_named_substitute_has_the_same_value(self) -> None:
        for kind, _, farads, volts, _ in CAPACITORS:
            for text in COMPONENTS[kind.DEFINITION.product.key].sourcing.substitutes:
                *maker, part_number = re.split(r" \(|: ", text)[0].split()
                if maker[0] not in ("any", "never"):
                    with self.subTest(substitute=text):
                        self.assertEqual(read_part_number(part_number), (farads, volts))

    def test_the_value_drives_the_simulation(self) -> None:
        """An ideal capacitor passes 2 x pi x f x C amperes for each volt."""
        for kind, part_number, farads, *_ in CAPACITORS:
            with self.subTest(part=part_number):
                circuit, _ = place(kind)
                amperes = 2 * math.pi * 10_000 * farads
                with circuit.check(
                    "nominal", ground=Nets.GROUND, purpose="capacitor AC response"
                ) as check:
                    check.ac_sweep(start_hz=1000, stop_hz=10000, points_per_decade=10)
                    supply = check.dc_supply(
                        "V1", Nets.SIGNAL, Nets.GROUND, volts=0, ac_volts=1
                    )
                    check.source_current(
                        supply,
                        between=(0.999 * amperes, 1.001 * amperes),
                        because="1 V at 10 kHz drives this current",
                    )
                self.assertAlmostEqual(
                    circuit.run("nominal")["result_board_0"] / amperes, 1, places=4
                )

    def test_the_native_land_is_the_one_in_the_makers_drawing(self) -> None:
        for kind, part_number, _, _, drawn in CAPACITORS:
            with self.subTest(part=part_number):
                pads = native_pads(place(kind)[0])
                self.assertEqual(drawn.misfits(pads), [])
                self.assertEqual(
                    [(pads[pin].net, pads[pin].shape) for pin in ("1", "2")],
                    [("SIGNAL", PadShape.RECTANGLE), ("GND", PadShape.RECTANGLE)],
                )

    def test_a_part_without_a_reviewed_land_is_rejected(self) -> None:
        for change in ({"manufacturer": "Another maker"}, {"package": "0402"}):
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(ValueError, "CAP_100N: no reviewed land"),
            ):
                chip_capacitor_definition(replace(CAP_100N, **change))
