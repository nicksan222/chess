"""The power socket must meet its plug: right contacts, right side, right edge."""

import importlib.util
import math
import shutil
import unittest
from dataclasses import replace

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    CopperLayer,
    Courtyard,
    Net,
    NoConnect,
    PackageRouting,
    Pad,
    PinRole,
    Placement,
    Point,
    RoutingPlan,
    Side,
)
from pcb.harness.base.pcbnew.design_rules import DesignRules, RuleArea
from pcb.harness.base.pcbnew.routing.run import route
from pcb.harness.base.pcbnew.routing.settings import RoutingSettings
from pcb.harness.base.pcbnew.rule_area_test import copper_findings
from shared.components import USB_C_RECEPTACLE
from shared.electronics.references import ComponentReference
from shared.electronics.usb_c_receptacle import UsbCReceptaclePin as Pin

from .strip_fixture import (
    BOARD,
    bare_holes,
    courtyard_margin_mm,
    native_lands,
    pin_one_mark,
    strip_placement,
)
from .usb_c_receptacle_16_pin import USB_C_RECEPTACLE_DEFINITION, UsbCReceptacle16Pin

J6 = ComponentReference.POWER_INPUT


class Nets(Net):
    SUPPLY = "VBUS"
    GROUND = "GND"
    CC1 = "CC1"
    CC2 = "CC2"


def place_socket(
    circuit: Circuit[Nets],
    placement: Placement | None = None,
    shell: Nets = Nets.GROUND,
    cc2: Nets = Nets.CC2,
) -> UsbCReceptacle16Pin:
    return circuit.place(
        UsbCReceptacle16Pin,
        reference=J6,
        placement=placement or strip_placement(J6),
        purpose="power input",
        vbus=Nets.SUPPLY,
        ground=Nets.GROUND,
        shell=shell,
        cc1=Nets.CC1,
        cc2=cc2,
    )


def on_the_board() -> Circuit[Nets]:
    """The socket at its shared place on the full-size board."""
    circuit = Circuit(Nets, outline=BOARD)
    place_socket(circuit)
    return circuit


class UsbCReceptacle16PinTest(unittest.TestCase):
    def test_contacts_face_the_plug_at_the_front_edge_of_the_underside(self) -> None:
        """Seen from above the row is mirrored: A1 lies towards +X, B1 towards -X."""
        lands = native_lands(on_the_board(), J6)
        for number, x_mm in (
            ("A1", -71.80),
            ("B12", -71.80),
            ("A4", -72.60),
            ("B9", -72.60),
            ("B8", -73.25),
            ("A5", -73.75),
            ("B7", -74.25),
            ("A6", -74.75),
            ("A7", -75.25),
            ("B6", -75.75),
            ("A8", -76.25),
            ("B5", -76.75),
            ("B4", -77.40),
            ("A9", -77.40),
            ("B1", -78.20),
            ("A12", -78.20),
        ):
            with self.subTest(contact=number):
                self.assertEqual(lands[number].x_mm, x_mm)
                self.assertFalse(lands[number].on_top)
                self.assertTrue(lands[number].on_bottom)
        # The mouth points to the front edge, so the contacts lie behind the body.
        self.assertEqual(lands["A5"].y_mm, -232.95)

    def test_every_net_reaches_all_of_its_contacts(self) -> None:
        lands = native_lands(on_the_board(), J6)
        nets = {number: land.net for number, land in lands.items() if land.net}
        self.assertEqual(
            nets,
            dict.fromkeys(("A4", "A9", "B4", "B9"), "VBUS")
            | dict.fromkeys(("A1", "A12", "B1", "B12"), "GND")
            | dict.fromkeys(("SH1", "SH2", "SH3", "SH4"), "GND")
            | {"A5": "CC1", "B5": "CC2"},
        )

    def test_data_and_side_band_contacts_are_explained_no_connects(self) -> None:
        part = place_socket(Circuit(Nets))
        unused = {
            endpoint.pin: connection.reason
            for endpoint, connection in part.pin_connections()
            if isinstance(connection, NoConnect)
        }
        self.assertEqual(set(unused), {"A6", "A7", "A8", "B6", "B7", "B8"})
        for reason in unused.values():
            self.assertRegex(reason, "power only")

    def test_lands_match_the_hro_drawing(self) -> None:
        """TYPE-C-31-M-12, sheet 1, recommended layout seen from the component side."""
        lands = native_lands(on_the_board(), J6)
        for number in ("A5", "A6", "A7", "A8", "B5", "B6", "B7", "B8"):
            self.assertEqual(lands[number].size, (0.30, 1.14), number)
        for number in ("A1", "A4", "A9", "A12", "B1", "B4", "B9", "B12"):
            # 1.14 mm less the 0.05 mm that keeps the peg holes at their distance.
            self.assertEqual(lands[number].size, (0.60, 1.09), number)
            self.assertAlmostEqual(
                lands[number].y_mm + 1.09 / 2, lands["A5"].y_mm + 1.14 / 2
            )

        def apart(first: str, second: str) -> float:
            return round(abs(lands[first].x_mm - lands[second].x_mm), 4)

        self.assertEqual(apart("A1", "B1"), 6.40)
        self.assertEqual(apart("A4", "B4"), 4.80)
        self.assertEqual(apart("B8", "B5"), 3.50)
        self.assertEqual(apart("A5", "A8"), 2.50)
        self.assertEqual(apart("B7", "B6"), 1.50)
        self.assertEqual(apart("A6", "A7"), 0.50)
        pegs = bare_holes(on_the_board(), J6)
        self.assertEqual(
            pegs, {(-75 - 2.89, -234.02, 0.60), (-75 + 2.89, -234.02, 0.60)}
        )
        # The contacts start 0.50 mm behind the pegs and end 1.64 mm behind them.
        self.assertAlmostEqual(lands["A5"].y_mm - 1.14 / 2, -234.02 + 0.50)
        self.assertAlmostEqual(lands["A5"].y_mm + 1.14 / 2, -234.02 + 1.64)

    def test_the_shell_stands_in_four_plated_slots(self) -> None:
        """Slots of the HRO drawing, with PCBWay's regular ring of 10 mil around them."""
        lands = native_lands(on_the_board(), J6)
        rear, front = -234.02 + 0.50, round(-234.02 + 0.50 - 4.18, 4)
        self.assertEqual(
            {
                land.place: (land.hole_mm, land.size)
                for number, land in lands.items()
                if number.startswith("SH")
            },
            {
                (-79.325, rear): ((0.60, 1.70), (1.108, 2.208)),
                (-70.675, rear): ((0.60, 1.70), (1.108, 2.208)),
                (-79.325, front): ((0.60, 1.40), (1.108, 1.908)),
                (-70.675, front): ((0.60, 1.40), (1.108, 1.908)),
            },
        )

    def test_the_substitute_fits_the_same_land(self) -> None:
        """GCT USB4105, sheet 1, revision B, against its own +-0.05 mm tolerance."""
        pattern = USB_C_RECEPTACLE_DEFINITION.land_pattern
        assert pattern is not None
        pads = {pad.physical_number: pad for pad in pattern.pads}
        front_shell, rear_shell = pads["SH3"], pads["SH1"]
        contact, peg = pads["A5"], pads["PEG1"]
        contact_front = contact.center.y_mm - contact.height_mm / 2
        for name, ours, theirs in (
            ("shell to shell", 2 * abs(rear_shell.center.x_mm), 8.64),
            ("contact row", contact_front - front_shell.center.y_mm, 4.18),
            ("contact length", contact.height_mm, 1.15),
            ("pegs", peg.center.y_mm - front_shell.center.y_mm, 3.68),
            ("peg to peg", 2 * abs(peg.center.x_mm), 5.78),
            ("peg hole", peg.drill_mm, 0.65),
            ("front of the body", front_shell.center.y_mm + 7.35 / 2, 2.60),
        ):
            with self.subTest(dimension=name):
                self.assertLessEqual(round(abs(ours - theirs), 4), 0.05)
        self.assertEqual(rear_shell.slot_mm, (0.60, 1.70))
        self.assertEqual(front_shell.slot_mm, (0.60, 1.40))

    def test_the_body_stands_exactly_its_overhang_past_the_board_edge(self) -> None:
        body_depth_mm = USB_C_RECEPTACLE_DEFINITION.product.body_mm[1]
        front_mm = strip_placement(J6).y_mm - body_depth_mm / 2
        self.assertAlmostEqual(-BOARD.height_mm / 2 - front_mm, 0.3)
        self.assertTrue(place_socket(Circuit(Nets)).fits(BOARD))

    def test_a_socket_further_out_is_rejected(self) -> None:
        place = strip_placement(J6)
        further = replace(place, y_mm=place.y_mm - 0.01)
        self.assertFalse(place_socket(Circuit(Nets), further).fits(BOARD))

    def test_the_courtyard_leaves_room_for_assembly(self) -> None:
        envelope_mm = USB_C_RECEPTACLE.require_envelope_mm()
        definition = USB_C_RECEPTACLE_DEFINITION
        self.assertGreaterEqual(courtyard_margin_mm(definition, envelope_mm), 0.25)
        for tight in (Courtyard(9.8, 9.0), Courtyard(10.26, 8.6)):
            with self.subTest(courtyard=tight):
                narrow = replace(definition, courtyard=tight)
                self.assertLess(courtyard_margin_mm(narrow, envelope_mm), 0.25)

    def test_shell_and_ground_contacts_need_one_net(self) -> None:
        with self.assertRaisesRegex(ValueError, "joined to the shell"):
            place_socket(Circuit(Nets), shell=Nets.SUPPLY)

    def test_the_cc_contacts_may_not_be_tied_together(self) -> None:
        with self.assertRaisesRegex(ValueError, "own pull-down"):
            place_socket(Circuit(Nets), cc2=Nets.CC1)

    def test_every_contact_is_passive_and_the_first_is_marked(self) -> None:
        definition = USB_C_RECEPTACLE_DEFINITION
        self.assertEqual(definition.pin_roles, dict.fromkeys(Pin, PinRole.PASSIVE))
        marks = definition.markings
        assert marks.pin_one is not None and marks.reference_at is not None
        self.assertEqual(pin_one_mark(on_the_board(), J6), (-71.8, -231.825))
        # Both marks stay readable behind the body once the socket is soldered.
        for mark in (marks.pin_one, marks.reference_at):
            self.assertGreater(mark.y_mm, definition.product.body_mm[1] / 2 + 0.5)

    def test_lands_keep_the_boards_distance_from_the_peg_holes(self) -> None:
        """The wide lands are trimmed for this, inside the drawing's tolerance."""
        pattern = USB_C_RECEPTACLE_DEFINITION.land_pattern
        assert pattern is not None
        pegs = tuple(pad for pad in pattern.pads if not pad.plated)
        needed_mm = DesignRules(RoutingSettings()).hole_clearance_mm
        for land in pattern.contacts:
            for peg in pegs:
                with self.subTest(land=land.physical_number, peg=peg.physical_number):
                    self.assertGreaterEqual(_distance(land, peg), needed_mm)
        ground = next(pad for pad in pattern.pads if pad.pin is Pin.GROUND_A1)
        as_drawn = replace(
            ground, height_mm=1.14, center=Point(ground.center.x_mm, 3.675)
        )
        self.assertAlmostEqual(_distance(as_drawn, pegs[0]), 0.20, places=3)


def _distance(land: Pad[Pin], hole: Pad[Pin]) -> float:
    """From the edge of a round hole to the rectangle around a land."""
    across = abs(land.center.x_mm - hole.center.x_mm) - land.width_mm / 2
    along = abs(land.center.y_mm - hole.center.y_mm) - land.height_mm / 2
    gap = math.hypot(max(across, 0.0), max(along, 0.0)) - hole.drill_mm / 2
    return round(gap, 6)


@unittest.skipUnless(
    importlib.util.find_spec("pcbnew") and shutil.which("kicad-cli"), "KiCad required"
)
class SocketCopperTest(unittest.TestCase):
    """KiCad's rule check of the lands and joins under the board's usual gap."""

    outline = BoardOutline(30, 30)
    # The same distance from the front edge as on the real board.
    placement = Placement(0, -15 + 3.375, side=Side.BOTTOM)
    # The strip's small vias set the least copper ring of the whole board, also for the
    # shell slots. The area lies elsewhere here, so it lends the socket no smaller gap.
    rules = DesignRules(
        RoutingSettings(),
        areas=(RuleArea("Strip", (5, 5, 10, 10), 0.2, 0.2, 0.6, 0.3),),
    )

    def routed(self) -> Circuit[Nets]:
        circuit = Circuit(Nets, outline=self.outline)
        place_socket(circuit, self.placement)
        route(circuit, RoutingPlan((Nets.GROUND,)), RoutingSettings())
        return circuit

    def test_ground_lands_reach_the_planes_through_the_shell_slots(self) -> None:
        circuit = self.routed()
        self.assertEqual(circuit.vias(), ())
        joins = circuit.traces()
        self.assertEqual({trace.net for trace in joins}, {Nets.GROUND})
        self.assertEqual({trace.layer for trace in joins}, {CopperLayer.BOTTOM})
        ends = {
            (round(abs(point.x_mm), 3), round(point.y_mm - self.placement.y_mm, 3))
            for trace in joins
            for point in (trace.start, trace.end)
        }
        self.assertEqual(ends, {(3.2, 3.45), (3.2, 3.95), (4.325, 3.45), (4.325, 3.95)})
        self.assertEqual(len(joins), 4)

    def test_lands_and_joins_pass_the_rule_check(self) -> None:
        self.assertEqual(copper_findings(self.routed(), self.rules), {})

    def test_the_lands_need_the_packages_own_gap(self) -> None:
        """Without its local rule, neighbours 0.20 mm apart break the board's 0.30 mm."""
        circuit = Circuit(Nets, outline=self.outline)
        circuit.place(
            BoardComponent,
            reference=J6,
            definition=replace(USB_C_RECEPTACLE_DEFINITION, routing=PackageRouting()),
            placement=self.placement,
            purpose="socket without its local rule",
            pins=place_socket(Circuit(Nets), self.placement).pins,
        )
        self.assertEqual(set(copper_findings(circuit, self.rules)), {"clearance"})
