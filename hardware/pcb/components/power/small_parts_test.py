"""The three-pin parts and the diodes of the input switch: their lands and their pins."""

import unittest

from pcb.components.drawn_land import DrawnLand
from pcb.components.fan_out import fan_out
from pcb.components.native_part import NativePad, native_pads, reference_obstacles
from pcb.components.power.pnp_transistor import PnpTransistor
from pcb.components.power.shunt_reference import ShuntReference
from pcb.components.power.signal_diode import SIGNAL_DIODE_DEFINITION, SignalDiode
from pcb.harness import BoardOutline, Circuit, Net, PadShape, Placement

# Diodes DS30086 Rev. 32-2, "Suggested pad layout" SOD123: X 0.900, Y 0.950, X1 4.050.
SOD_123 = DrawnLand((2.25, 2.25), (0.9, 0.9), (0.95, 0.95), (4.05, 4.05))
# The same page: the terminals span 3.55 to 3.85.
LARGEST_SPAN_MM = 3.85


class Nets(Net):
    SUPPLY = "SUPPLY"
    BASE = "BASE"
    GATE = "GATE"


def pnp() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(30, 30))
    circuit.place(
        PnpTransistor,
        reference="Q4",
        placement=Placement(0, 0),
        purpose="component contract check",
        emitter=Nets.SUPPLY,
        base=Nets.BASE,
        collector=Nets.GATE,
    )
    return circuit


def reference() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(30, 30))
    circuit.place(
        ShuntReference,
        reference="U81",
        placement=Placement(0, 0),
        purpose="component contract check",
        output=Nets.SUPPLY,
        ground=Nets.GATE,
    )
    return circuit


def diode() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(30, 30))
    circuit.place(
        SignalDiode,
        reference="D2",
        placement=Placement(0, 0),
        purpose="component contract check",
        cathode=Nets.SUPPLY,
        anode=Nets.GATE,
    )
    return circuit


class SmallPartsTest(unittest.TestCase):
    def test_the_lands_of_three_pins_are_the_drawn_ones(self) -> None:
        """onsemi MMBT3906LT1/D Rev. 11, case 318, and the pins on the first pages.

        Three pads of 0.9 x 0.8: two 1.9 apart, the third 2.0 beside their middle. The
        reference holds pins 1 and 2 together, so a part that exchanges them fits as well.
        """
        for circuit, nets in (
            (pnp(), ("BASE", "SUPPLY", "GATE")),
            (reference(), ("SUPPLY", "SUPPLY", "GATE")),
        ):
            with self.subTest(nets=nets):
                self.assertEqual(
                    native_pads(circuit),
                    {
                        number: NativePad(x_mm, y_mm, 0.9, 0.8, PadShape.RECTANGLE, net)
                        for number, x_mm, y_mm, net in (
                            ("1", -1.0, 0.95, nets[0]),
                            ("2", -1.0, -0.95, nets[1]),
                            ("3", 1.0, 0, nets[2]),
                        )
                    },
                )

    def test_the_land_of_the_diode_is_the_drawn_one(self) -> None:
        pads = native_pads(diode())
        self.assertEqual(SOD_123.misfits(pads), [])
        self.assertEqual([pads[pin].net for pin in ("1", "2")], ["SUPPLY", "GATE"])
        outer_mm = pads["2"].x_mm + pads["2"].width_mm / 2
        self.assertGreater(outer_mm - LARGEST_SPAN_MM / 2, 0.09)

    def test_the_dot_marks_the_cathode(self) -> None:
        marks = SIGNAL_DIODE_DEFINITION.markings
        assert marks.pin_one is not None
        self.assertLess(marks.pin_one.x_mm, 0)

    def test_the_names_are_readable_and_every_pin_can_leave(self) -> None:
        for circuit in (pnp(), reference(), diode()):
            used = {pad.net for pad in native_pads(circuit).values()}
            with self.subTest(nets=used):
                self.assertEqual(reference_obstacles(circuit), [])
                self.assertEqual(fan_out(circuit), {})
                self.assertEqual({via.net.label for via in circuit.vias()}, used)
