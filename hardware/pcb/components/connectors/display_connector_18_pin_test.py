"""The screen cable must meet the right contacts, and thin tracks must reach them."""

import importlib.util
import shutil
import unittest
from dataclasses import replace
from pathlib import Path

from pcb.harness import (
    Circuit,
    CopperLayer,
    Courtyard,
    Net,
    NoConnect,
    PinRole,
    Placement,
    Point,
    RoutingPlan,
    Trace,
    Via,
)
from pcb.harness.base.pcbnew.design_rules import DesignRules, RuleArea
from pcb.harness.base.pcbnew.routing.run import route
from pcb.harness.base.pcbnew.routing.settings import RoutingSettings
from pcb.harness.base.pcbnew.rule_area_test import copper_findings
from shared.components import DISPLAY_CONNECTOR
from shared.dimensions import PCB_CENTER_OFFSET_Y_MM
from shared.dimensions.track_plan import Copper, read_track_plan
from shared.electronics.display_connector import DisplayConnectorPin as Pin
from shared.electronics.references import ComponentReference

from .display_connector_18_pin import (
    DISPLAY_CONNECTOR_DEFINITION,
    DisplayConnector18Pin,
)
from .strip_fixture import (
    BOARD,
    courtyard_margin_mm,
    native_lands,
    paste_openings,
    pin_one_mark,
    strip_placement,
)

J5 = ComponentReference.DISPLAY_CONNECTOR
PLAN = (
    Path(__file__).parents[4]
    / "docs/superpowers/specs/2026-12-24-final-hardware-strip-tracks.csv"
)
UNUSED = {"10", "11", "16", "17", "18"}


class Nets(Net):
    """Nets by the names that the track plan uses for them."""

    THREE_VOLTS_THREE = "+3V3"
    GROUND = "GND"
    BACKLIGHT = "LCD_BL_PWM"
    CLOCK = "LCD_SCLK_CABLE"
    DATA_TO_DISPLAY = "LCD_MOSI_CABLE"
    DATA_FROM_DISPLAY = "LCD_MISO"
    DATA_OR_COMMAND = "LCD_DC"
    DISPLAY_RESET_N = "LCD_RST_N"
    DISPLAY_SELECT_N = "LCD_CS_N"
    TOUCH_RESET_N = "TOUCH_RST_N"
    TOUCH_CLOCK = "TOUCH_SCL"
    TOUCH_DATA = "TOUCH_SDA"
    TOUCH_INTERRUPT_N = "TOUCH_INT_N"


def place_connector(
    circuit: Circuit[Nets], placement: Placement | None = None
) -> DisplayConnector18Pin:
    return circuit.place(
        DisplayConnector18Pin,
        reference=J5,
        placement=placement or strip_placement(J5),
        purpose="screen and touch cable",
        three_volts_three=Nets.THREE_VOLTS_THREE,
        backlight=Nets.BACKLIGHT,
        ground=Nets.GROUND,
        clock=Nets.CLOCK,
        data_to_display=Nets.DATA_TO_DISPLAY,
        data_from_display=Nets.DATA_FROM_DISPLAY,
        data_or_command=Nets.DATA_OR_COMMAND,
        display_reset_n=Nets.DISPLAY_RESET_N,
        display_select_n=Nets.DISPLAY_SELECT_N,
        touch_reset_n=Nets.TOUCH_RESET_N,
        touch_clock=Nets.TOUCH_CLOCK,
        touch_data=Nets.TOUCH_DATA,
        touch_interrupt_n=Nets.TOUCH_INTERRUPT_N,
    )


def planned_escapes() -> tuple[Copper, ...]:
    """The planned underside tracks that end at the connector, and their far vias."""
    plan = read_track_plan(PLAN.read_text())
    tracks = tuple(
        copper
        for copper in plan
        if copper.sides == (True,) and copper.end[0] == 56.5 and copper.width_mm == 0.15
    )
    starts = {track.start for track in tracks}
    vias = tuple(
        copper for copper in plan if len(copper.sides) == 2 and copper.start in starts
    )
    return tracks + vias


class DisplayConnector18PinTest(unittest.TestCase):
    def test_contact_1_is_the_vcc_end_nearest_the_front_edge(self) -> None:
        circuit = Circuit(Nets, outline=BOARD)
        place_connector(circuit)
        lands = native_lands(circuit, J5)
        for index, pin in enumerate(Pin):
            with self.subTest(pin=pin.name):
                land = lands[str(pin)]
                self.assertEqual(land.place, (56.5, round(-204.25 + 0.5 * index, 4)))
                self.assertEqual((land.on_top, land.on_bottom), (False, True))
        self.assertEqual(lands["1"].net, Nets.THREE_VOLTS_THREE.label)
        # The mouth and the tabs lie on the side of the screen, towards -X.
        self.assertEqual(lands["MP1"].place, (54.0, -205.25))
        self.assertEqual(lands["MP2"].place, (54.0, -194.75))
        body = DISPLAY_CONNECTOR_DEFINITION.model_3d
        assert body is not None
        self.assertAlmostEqual(body.solids[0].center_mm[1], 0.70)

    def test_every_planned_track_ends_on_the_land_of_its_net(self) -> None:
        circuit = Circuit(Nets, outline=BOARD)
        place_connector(circuit)
        nets = {land.place: land.net for land in native_lands(circuit, J5).values()}
        tracks = [copper for copper in planned_escapes() if len(copper.sides) == 1]
        self.assertEqual({track.net for track in tracks}, {nets[t.end] for t in tracks})
        for track in tracks:
            with self.subTest(net=track.net):
                self.assertEqual(nets[track.end], track.net)
        self.assertEqual(len(tracks), len(Nets) - 2)

    def test_lands_match_both_makers_drawings(self) -> None:
        """HCTL HC-FPC-05-09-NRLTAG sheet 1, Hirose FH34 pages 8 and 9: equal numbers."""
        circuit = Circuit(Nets, outline=BOARD)
        place_connector(circuit)
        lands = native_lands(circuit, J5)
        contacts = [lands[str(pin)] for pin in Pin]
        # Turned by 90 degrees: the length of a land lies along X.
        self.assertEqual({land.size for land in contacts}, {(0.80, 0.30)})
        self.assertEqual(round(contacts[-1].y_mm - contacts[0].y_mm, 4), 8.50)
        tabs = (lands["MP1"], lands["MP2"])
        self.assertEqual({tab.size for tab in tabs}, {(0.80, 0.40)})
        across = tabs[1].y_mm - tabs[0].y_mm
        self.assertAlmostEqual(across - 0.40, 10.10)
        self.assertAlmostEqual(across + 0.40, 10.90)
        # From the ends of the contact lands to the ends of the tabs.
        self.assertAlmostEqual((56.5 + 0.40) - (tabs[0].x_mm - 0.40), 3.30)

    def test_paste_matches_both_makers_drawings(self) -> None:
        """HCTL sheet 1, "Metal mask", and Hirose FH34 page 8: 0.25 x 0.65 mm for each
        contact, beginning at the outer end of its land. The tabs are covered all over.
        """
        circuit = Circuit(Nets, outline=BOARD)
        place_connector(circuit)
        openings = sorted(paste_openings(circuit, J5), key=lambda opening: opening.y_mm)
        self.assertEqual(
            [opening.place for opening in openings],
            [(56.575, round(-204.25 + 0.5 * index, 4)) for index in range(18)],
        )
        self.assertEqual({opening.size for opening in openings}, {(0.65, 0.25)})
        pattern = DISPLAY_CONNECTOR_DEFINITION.land_pattern
        assert pattern is not None
        self.assertEqual(
            [pad.physical_number for pad in pattern.pads if not pad.paste_openings],
            ["MP1", "MP2"],
        )

    def test_tabs_are_grounded_and_unused_contacts_explained(self) -> None:
        circuit = Circuit(Nets, outline=BOARD)
        part = place_connector(circuit)
        lands = native_lands(circuit, J5)
        for number in ("3", "MP1", "MP2"):
            self.assertEqual(lands[number].net, Nets.GROUND.label)
        unused = {
            str(pin): connection.reason
            for pin, connection in part.pins.items()
            if isinstance(connection, NoConnect)
        }
        self.assertEqual(set(unused), UNUSED)
        self.assertRegex(unused["10"], "SD card")
        self.assertTrue(all(lands[number].net == "" for number in UNUSED))

    def test_every_contact_is_passive_and_the_first_is_marked(self) -> None:
        definition = DISPLAY_CONNECTOR_DEFINITION
        self.assertEqual(definition.pin_roles, dict.fromkeys(Pin, PinRole.PASSIVE))
        marks = definition.markings
        assert marks.pin_one is not None and marks.reference_at is not None
        # Beside contact 1 and beside the housing, so it stays in sight.
        self.assertEqual(marks.pin_one.y_mm, 2.0)
        self.assertLess(marks.pin_one.x_mm + 0.25, -definition.product.body_mm[0] / 2)
        circuit = Circuit(Nets, outline=BOARD)
        place_connector(circuit)
        self.assertEqual(pin_one_mark(circuit, J5), (56.5, -206.0))

    def test_the_courtyard_leaves_room_around_the_open_lever(self) -> None:
        envelope_mm = DISPLAY_CONNECTOR.require_envelope_mm()
        definition = DISPLAY_CONNECTOR_DEFINITION
        self.assertGreaterEqual(courtyard_margin_mm(definition, envelope_mm), 0.25)
        for tight in (Courtyard(11.4, 5.5), Courtyard(11.65, 4.9)):
            with self.subTest(courtyard=tight):
                narrow = replace(definition, courtyard=tight)
                self.assertLess(courtyard_margin_mm(narrow, envelope_mm), 0.25)

    def test_the_fine_area_covers_the_lands_and_the_planned_vias(self) -> None:
        area = place_connector(Circuit(Nets)).escape_area()
        self.assertEqual(
            (
                area.track_width_mm,
                area.clearance_mm,
                area.via_diameter_mm,
                area.via_drill_mm,
            ),
            (0.15, 0.16, 0.50, 0.20),
        )
        left, bottom, right, top = area.area
        for copper in planned_escapes():
            reach = copper.width_mm / 2
            for x_mm, y_mm in (copper.start, copper.end):
                y_from_centre_mm = y_mm - PCB_CENTER_OFFSET_Y_MM
                with self.subTest(copper=copper.name):
                    self.assertLessEqual(left, x_mm - reach)
                    self.assertLessEqual(x_mm + reach, right)
                    self.assertLessEqual(bottom, y_from_centre_mm - reach)
                    self.assertLessEqual(y_from_centre_mm + reach, top)


@unittest.skipUnless(
    importlib.util.find_spec("pcbnew") and shutil.which("kicad-cli"), "KiCad required"
)
class DisplayEscapeTest(unittest.TestCase):
    """The planned tracks at the real connector, judged by KiCad's rule check."""

    def findings(
        self, placement: Placement | None = None, area: RuleArea | None = None
    ) -> dict[str, int]:
        circuit = Circuit(Nets, outline=BOARD)
        part = place_connector(circuit, placement)
        areas = (area or part.escape_area(),)
        power = (Nets.GROUND, Nets.THREE_VOLTS_THREE)
        route(circuit, RoutingPlan(power), RoutingSettings(), areas)
        self.assertEqual(len(circuit.vias()), 4)
        for copper in planned_escapes():
            net = Nets(copper.net)
            start, end = (
                Point(x_mm, y_mm - PCB_CENTER_OFFSET_Y_MM)
                for x_mm, y_mm in (copper.start, copper.end)
            )
            if len(copper.sides) == 2:
                circuit.via(Via(net, start, copper.width_mm, areas[0].via_drill_mm))
            else:
                circuit.trace(
                    Trace(net, start, end, CopperLayer.BOTTOM, copper.width_mm)
                )
        rules = DesignRules(
            RoutingSettings(),
            process_clearance_mm=0.16,
            process_annular_ring_mm=0.15,
            areas=areas,
        )
        return dict(copper_findings(circuit, rules))

    def test_the_planned_tracks_and_power_vias_pass(self) -> None:
        self.assertEqual(self.findings(), {})

    def test_a_connector_turned_round_is_caught(self) -> None:
        """Half a turn swaps the ends of the cable, so the tracks meet wrong nets."""
        area = place_connector(Circuit(Nets)).escape_area()
        place = strip_placement(J5)
        turned = replace(
            place, rotation_degrees=place.rotation_degrees + 180, x_mm=58.5
        )
        self.assertGreater(self.findings(turned, area).get("shorting_items", 0), 0)

    def test_the_boards_usual_gap_is_too_large_here(self) -> None:
        elsewhere = RuleArea("Elsewhere", (0, 0, 9, 9), 0.15, 0.16, 0.5, 0.2)
        with self.assertRaisesRegex(ValueError, "copper conflict"):
            self.findings(area=elsewhere)
