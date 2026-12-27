"""A board made to contract fits; every other board is refused with the reason."""

import unittest
from collections.abc import Iterable
from dataclasses import replace

from cad.board.tests.stand_in_board import stand_in_part, stand_in_snapshot
from cad.harness.base.pcb import PcbPart, PcbSnapshot
from shared import dimensions as d
from shared.components import CAP_100N
from shared.electronics.references import ComponentReference as Reference

from .clearance import violations

BOARD = stand_in_snapshot()


def part(reference: str) -> PcbPart:
    return next(part for part in BOARD.parts if part.reference == reference)


def with_part(changed: PcbPart) -> PcbSnapshot:
    """The board with one part changed, or with one part more."""
    others = (part for part in BOARD.parts if part.reference != changed.reference)
    return replace(BOARD, parts=(*others, changed))


def extra(place: tuple[float, float], height: float, *, bottom: bool) -> PcbPart:
    """A small part that the contract does not know, like a capacitor beside an LED."""
    size = replace(CAP_100N, envelope_mm=(2.0, 1.0, height))
    return stand_in_part("X9", d.BoardPlacement(size, place, 90.0, bottom))


class ClearanceTest(unittest.TestCase):
    def assert_refused(self, board: PcbSnapshot, *reasons: str) -> None:
        found = violations(board)
        for reason in reasons:
            self.assertTrue(
                any(reason in violation for violation in found),
                f"{reason!r} is not among {found}",
            )

    def test_a_board_made_to_contract_fits_with_every_pi(self) -> None:
        self.assertEqual(violations(BOARD), ())

    def test_every_connector_is_judged_where_the_board_really_has_it(self) -> None:
        for reference, move, reason in (
            (Reference.POWER_INPUT, (3.0, 0.0), "USB-C plug beside its opening"),
            (Reference.DISPLAY_CONNECTOR, (-11.0, 0.0), "to the screen opening"),
            (Reference.HOST_GPIO_HEADER, (-8.0, 0.0), "to the Pi opening"),
            (Reference.ROCKER_HEADER, (-25.0, 0.0), "to the case ledge"),
            (Reference.FIVE_VOLT_BULK, (-20.0, 0.0), "rocker lead"),
        ):
            with self.subTest(reference=reference):
                there = part(reference.value)
                x, y = there.position_mm
                here = replace(there, position_mm=(x + move[0], y + move[1]))
                self.assert_refused(with_part(here), reason)

    def test_a_part_on_the_wrong_side_is_refused(self) -> None:
        header = part(Reference.ROCKER_HEADER.value)
        self.assert_refused(
            with_part(replace(header, bottom=False)), "ROCKER_HEADER under the plate"
        )

    def test_a_missing_part_and_a_larger_one_are_refused(self) -> None:
        reference = Reference.DISPLAY_CONNECTOR.value
        rest: Iterable[PcbPart] = (p for p in BOARD.parts if p.reference != reference)
        self.assert_refused(
            replace(BOARD, parts=tuple(rest)), f"{reference} is not on the board"
        )
        width, depth, height = part(reference).body_mm
        larger = replace(part(reference), body_mm=(width, depth, height + 0.1))
        self.assert_refused(
            with_part(larger), f"{reference} is larger than its contract allows"
        )

    def test_a_sensor_or_led_beside_its_place_is_refused(self) -> None:
        """A magnet sits over the sensor and a window over the LED."""
        for group, name in ((BOARD.sensors, "sensor"), (BOARD.leds, "LED")):
            there = part(group["C5"])
            x, y = there.position_mm
            with self.subTest(part=name):
                self.assert_refused(
                    with_part(replace(there, position_mm=(x, y + 0.1))),
                    f"{name} of C5: 0.10 mm from its place",
                )

    def test_parts_the_contract_does_not_know_are_measured_too(self) -> None:
        screw = d.PCB_SUPPORT_POSITIONS_MM[5]
        spacer = d.PI_SPACER_POSITIONS_MM[0]
        free = (screw[0] + 12.0, screw[1])
        beside_screen = (d.PCB_SCREEN_OPENING_MM.x0 + 0.6, d.SCREEN_CENTER_MM[1])
        for place, height, bottom, reason in (
            ((screw[0] + 4.0, screw[1]), 1.0, False, "X9 to board screw"),
            ((screw[0] + 4.0, screw[1]), 1.0, True, "X9 to boss"),
            ((spacer[0] + 3.0, spacer[1]), 1.0, True, "X9 to spacer"),
            (beside_screen, 1.0, False, "X9 to screen circuit board and LCD"),
            (free, d.PCB_TO_PLATE_GAP_MM, False, "X9 under the plate"),
            (free, d.CASE_CAVITY_HEIGHT_MM, True, "X9 above the floor"),
            ((d.PCB_OUTLINE_MM.x1 - 2.0, 0.0), 1.0, True, "X9 to the case ledge"),
        ):
            with self.subTest(reason=reason):
                added = with_part(extra(place, height, bottom=bottom))
                self.assert_refused(added, reason)
                harmless = with_part(extra(free, 1.0, bottom=bottom))
                self.assertEqual(violations(harmless), ())

    def test_a_reason_that_holds_for_every_pi_is_given_once(self) -> None:
        screw = d.PCB_SUPPORT_POSITIONS_MM[5]
        found = violations(with_part(extra(screw, 1.0, bottom=False)))
        self.assertEqual(len(found), len(set(found)))


if __name__ == "__main__":
    unittest.main()
