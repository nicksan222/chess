"""The eFuse guards the whole board: its land, its pins and its copper must be right."""

import unittest
from collections import Counter
from dataclasses import replace

import pcbnew

from pcb.components.capacitors.capacitor_10_microfarad import Capacitor10Microfarad
from pcb.components.fan_out import fan_out
from pcb.components.native_part import (
    NativePad,
    native_pads,
    native_paste_openings,
    reference_obstacles,
)
from pcb.components.power.electronic_fuse import EFUSE_DEFINITION, ElectronicFuse
from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    ComponentDefinition,
    Net,
    NoConnect,
    PackagePath,
    PadShape,
    PinRole,
    Placement,
    Point,
)
from pcb.harness.base.pcbnew.render.board import render_board
from shared.components import EFUSE
from shared.dimensions.strip import STRIP_PLACEMENTS
from shared.electronics.efuse import EfusePin
from shared.electronics.references import ComponentReference


class Nets(Net):
    VBUS = "VBUS"
    FIVE_VOLTS = "+5V"
    GROUND = "GND"
    ENABLE = "ENABLE"
    OVERVOLTAGE = "OVLO"
    FAULT = "FAULT"
    SLEW = "DVDT"
    LIMIT = "ILM"
    TIMER = "ITIMER"


PINS = {
    EfusePin.ENABLE_UVLO: Nets.ENABLE,
    EfusePin.OVERVOLTAGE_LOCKOUT: Nets.OVERVOLTAGE,
    EfusePin.AUXILIARY_OFF: NoConnect("the auxiliary-off output is not used"),
    EfusePin.FAULT_N: Nets.FAULT,
    EfusePin.INPUT: Nets.VBUS,
    EfusePin.OUTPUT: Nets.FIVE_VOLTS,
    EfusePin.SLEW_RATE: Nets.SLEW,
    EfusePin.GROUND: Nets.GROUND,
    EfusePin.CURRENT_LIMIT: Nets.LIMIT,
    EfusePin.OVERCURRENT_TIMER: Nets.TIMER,
}


def board() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(40, 40))
    circuit.place(
        ElectronicFuse,
        reference="U74",
        placement=Placement(0, 0),
        purpose="component contract check",
        enable_uvlo=Nets.ENABLE,
        overvoltage_lockout=Nets.OVERVOLTAGE,
        auxiliary_off=NoConnect("the auxiliary-off output is not used"),
        fault_n=Nets.FAULT,
        input=Nets.VBUS,
        output=Nets.FIVE_VOLTS,
        slew_rate=Nets.SLEW,
        ground=Nets.GROUND,
        current_limit=Nets.LIMIT,
        overcurrent_timer=Nets.TIMER,
    )
    return circuit


def board_with(definition: ComponentDefinition[EfusePin]) -> Circuit[Nets]:
    """The same part with a changed definition, to see a fault being caught."""
    circuit = Circuit(Nets, outline=BoardOutline(40, 40))
    circuit.place(
        BoardComponent,
        reference="U74",
        definition=definition,
        placement=Placement(0, 0),
        purpose="component contract check",
        pins=PINS,
    )
    return circuit


class ElectronicFuseTest(unittest.TestCase):
    def test_the_native_land_is_the_drawn_one(self) -> None:
        """TI SLVSFC9C p73, RPW0010A land pattern example, 4225183/A.

        The side pads are 0.60 long on centres 1.80 apart; the inner ones are 0.25 high
        and 0.45 apart, the bars of the corner pads 0.30 high at 1.40. The two power
        bars measure 0.30 x 2.40 and stand 0.50 apart.
        """
        pads = native_pads(board())

        def side(x_mm: float, y_mm: float, net: str) -> NativePad:
            corner = abs(y_mm) == 0.7
            height, shape = (
                (0.3, PadShape.CUSTOM) if corner else (0.25, PadShape.RECTANGLE)
            )
            return NativePad(x_mm, y_mm, 0.6, height, shape, net)

        pads = {**pads, "3": replace(pads["3"], net="open")}
        self.assertEqual(
            pads,
            {
                "1": side(-0.9, 0.7, "ENABLE"),
                "2": side(-0.9, 0.225, "OVLO"),
                "3": side(-0.9, -0.225, "open"),
                "4": side(-0.9, -0.7, "FAULT"),
                "5": NativePad(-0.25, 0, 0.3, 2.4, PadShape.RECTANGLE, "VBUS"),
                "6": NativePad(0.25, 0, 0.3, 2.4, PadShape.RECTANGLE, "+5V"),
                "7": side(0.9, -0.7, "DVDT"),
                "8": side(0.9, -0.225, "GND"),
                "9": side(0.9, 0.225, "ILM"),
                "10": side(0.9, 0.7, "ITIMER"),
            },
        )

    def test_the_corner_pads_have_their_arms(self) -> None:
        """Same page: each is 0.65 high, with an arm 0.25 wide at 0.725 from the middle.

        So the arm runs from 0.60 to 0.85 across and up to 1.20, and the bar from 0.55
        to 0.85 up and out to 1.20. Points 0.01 on either side of each edge prove it.
        """
        (footprint,) = render_board(board()).GetFootprints()
        middle = footprint.GetPosition()
        corners = {"1": (-1, 1), "4": (-1, -1), "7": (1, -1), "10": (1, 1)}
        on_copper = (
            (0.61, 1.19),
            (0.84, 1.19),
            (0.61, 0.56),
            (1.19, 0.56),
            (1.19, 0.84),
        )
        off_copper = ((0.59, 0.9), (0.86, 0.9), (0.7, 1.21), (0.9, 0.54), (1.21, 0.7))
        for pad in footprint.Pads():
            if pad.GetNumber() not in corners:
                continue
            across, up = corners[pad.GetNumber()]
            for x_mm, y_mm in on_copper + off_copper:
                at = pcbnew.VECTOR2I(
                    middle.x + pcbnew.FromMM(across * x_mm),
                    middle.y - pcbnew.FromMM(up * y_mm),
                )
                with self.subTest(pad=pad.GetNumber(), at=(x_mm, y_mm)):
                    self.assertEqual(pad.HitTest(at), (x_mm, y_mm) in on_copper)

    def test_the_paste_is_the_drawn_one(self) -> None:
        """TI SLVSFC9C p74, RPW0010A stencil design example, 4225183/A.

        Each long pad gets two pieces of 0.28 x 1.06 at 0.63 from the middle. A corner
        pad gets a bar of 0.60 x 0.275 at 0.225 + 0.4625, and an arm of 0.225 x 0.65 on
        centres 1.425 and 1.75 apart. The inner pads are covered all over.
        """
        corners = [(across, up) for across in (-1, 1) for up in (-1, 1)]
        self.assertEqual(
            native_paste_openings(board()),
            {
                *((0.25 * across, 0.63 * up, 0.28, 1.06) for across, up in corners),
                *((0.9 * across, 0.6875 * up, 0.6, 0.275) for across, up in corners),
                *((0.7125 * across, 0.875 * up, 0.225, 0.65) for across, up in corners),
            },
        )

    def test_the_paste_covers_as_much_as_the_maker_says(self) -> None:
        """Same page: 93 % of the pads 1, 4, 7 and 10, and 82 % of the pads 5 and 6."""
        pattern = EFUSE_DEFINITION.land_pattern
        assert pattern is not None
        for pad in pattern.pads:
            pieces = [
                opening.width_mm * opening.height_mm for opening in pad.paste_openings
            ]
            if pad.shape is PadShape.CUSTOM:
                # The bar and the arm share 0.225 x 0.275. The land is an L as well.
                share = (sum(pieces) - 0.225 * 0.275) / (0.6 * 0.3 + 0.25 * 0.35)
                self.assertAlmostEqual(share, 0.93, delta=0.005)
            elif pieces:
                self.assertAlmostEqual(sum(pieces) / (0.3 * 2.4), 0.82, delta=0.005)
            else:
                self.assertEqual((pad.width_mm, pad.height_mm), (0.6, 0.25))

    def test_the_pin_roles_are_those_of_the_datasheet(self) -> None:
        """TI SLVSFC9C, Table 5-1, column "Type"."""
        self.assertEqual(EFUSE_DEFINITION.product.part_number, "TPS259470ARPWR")
        self.assertEqual(
            {str(pin): role for pin, role in EFUSE_DEFINITION.pin_roles.items()},
            {
                "1": PinRole.INPUT,
                "2": PinRole.INPUT,
                "3": PinRole.OPEN_DRAIN,
                "4": PinRole.OPEN_DRAIN,
                "5": PinRole.POWER_INPUT,
                "6": PinRole.POWER_OUTPUT,
                "7": PinRole.OUTPUT,
                "8": PinRole.POWER_INPUT,
                "9": PinRole.OUTPUT,
                "10": PinRole.OUTPUT,
            },
        )

    def test_the_marks_show_pin_one_and_the_name(self) -> None:
        marks = EFUSE_DEFINITION.markings
        assert marks.pin_one is not None
        half_body_mm = EFUSE.require_envelope_mm()[0] / 2
        self.assertLess(marks.pin_one.x_mm + 0.25, -half_body_mm)
        self.assertGreater(marks.pin_one.y_mm, 0.7)
        self.assertEqual(reference_obstacles(board()), [])

    def test_the_package_copper_passes_the_rule_check(self) -> None:
        circuit = board()
        self.assertEqual(fan_out(circuit), {})
        self.assertEqual(
            Counter(via.net for via in circuit.vias()),
            {
                # The supply leaves for its plane; TI wants many vias at IN and OUT.
                Nets.FIVE_VOLTS: 6,
                Nets.GROUND: 1,
                Nets.ENABLE: 1,
                Nets.OVERVOLTAGE: 1,
                Nets.FAULT: 1,
                Nets.SLEW: 1,
                Nets.LIMIT: 1,
                Nets.TIMER: 1,
            },
        )

    def test_copper_that_misses_its_pad_is_found(self) -> None:
        """The planes would hide a missing neck: they join what is behind it."""
        routing = EFUSE_DEFINITION.routing
        for pin in (EfusePin.INPUT, EfusePin.OUTPUT, EfusePin.ENABLE_UVLO):
            first = next(path for path in routing.paths if str(path.pin) == str(pin))
            paths = tuple(path for path in routing.paths if path is not first)
            broken = replace(EFUSE_DEFINITION, routing=replace(routing, paths=paths))
            with self.subTest(pin=pin):
                self.assertEqual(
                    fan_out(board_with(broken)), {"copper without a pad": 1}
                )

    def test_the_output_copper_clears_the_capacitor_beside_it(self) -> None:
        """At the planned distance the capacitor's ground via drops next to the bar."""
        fuse = STRIP_PLACEMENTS[ComponentReference.INPUT_EFUSE]
        planned = STRIP_PLACEMENTS[ComponentReference.EFUSE_OUTPUT_1]
        circuit = board()
        circuit.place(
            Capacitor10Microfarad,
            reference="C2",
            placement=Placement(
                planned.x_mm - fuse.x_mm,
                planned.y_mm - fuse.y_mm,
                planned.rotation_degrees,
            ),
            purpose="first output capacitor",
            terminal_a=Nets.FIVE_VOLTS,
            terminal_b=Nets.GROUND,
        )
        power = (Nets.GROUND, Nets.FIVE_VOLTS)
        self.assertEqual(fan_out(circuit, power=power), {})

    def test_every_port_is_the_end_of_its_own_pin(self) -> None:
        routing = EFUSE_DEFINITION.routing
        ends = {
            (path.pin, point) for path in routing.paths for point in path.points[-1:]
        }
        pins = {
            "input_north": EfusePin.INPUT,
            "input_south": EfusePin.INPUT,
            "output_north": EfusePin.OUTPUT,
            "output_south": EfusePin.OUTPUT,
            "enable": EfusePin.ENABLE_UVLO,
            "overvoltage": EfusePin.OVERVOLTAGE_LOCKOUT,
            "fault": EfusePin.FAULT_N,
            "slew_rate": EfusePin.SLEW_RATE,
            "ground": EfusePin.GROUND,
            "current_limit": EfusePin.CURRENT_LIMIT,
            "timer": EfusePin.OVERCURRENT_TIMER,
        }
        self.assertEqual(dict(routing.ports).keys(), pins.keys())
        for name, point in routing.ports:
            with self.subTest(port=name):
                self.assertIn((pins[name], point), ends)

    def test_the_two_open_drains_touch_no_other_pin(self) -> None:
        """Pin 3 stays open; pin 4 must never reach the over-voltage pin beside it."""
        routing = EFUSE_DEFINITION.routing
        self.assertNotIn(EfusePin.AUXILIARY_OFF, {path.pin for path in routing.paths})
        overvoltage = dict(routing.ports)["overvoltage"]
        bridge = PackagePath(
            EfusePin.FAULT_N,
            (Point(-0.9, -0.7), Point(-1.5, -0.7), Point(overvoltage.x_mm, 0)),
            0.2,
        )
        bridged = replace(
            EFUSE_DEFINITION, routing=replace(routing, paths=(*routing.paths, bridge))
        )
        with self.assertRaisesRegex(ValueError, "copper conflict: .*U74/4"):
            fan_out(board_with(bridged))
