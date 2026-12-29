"""Contract tests for package-local copper pad declarations.

These tests exercise the model's shape, drill and numbering invariants. They
do not prove a manufacturer's land-pattern dimensions, solderability or a
finished board's connectivity.
"""

import unittest
from enum import StrEnum

from pcb.harness.base.pcbnew.pad import Pad, PadKind, PadShape, PasteOpening
from pcb.harness.base.pcbnew.point import Point


class Pin(StrEnum):
    """Single logical contact used by these pad validation examples."""

    A = "1"


class PadTest(unittest.TestCase):
    def test_smd_pad_has_no_drill(self) -> None:
        """Surface pads default to SMD with the logical pin as pad number.

        The assertions prove the default kind and fallback number. They do not
        prove the dimensions match a real package or that the pad is connected
        to a board net.
        """
        pad = Pad(Pin.A, Point(-0.8, 0), 0.7, 0.8)
        # The default selects surface-mount copper and therefore no drill.
        self.assertEqual(pad.kind, PadKind.SURFACE)
        # The fallback number is a KiCad identity, not printed board text.
        self.assertEqual(pad.physical_number, "1")

    def test_drilled_pad_needs_a_hole_smaller_than_copper(self) -> None:
        """A hole larger than the pad would remove the copper ring, so it fails.

        The assertion proves this oversized drill is rejected. It does not prove
        a valid annulus meets a particular fabricator's minimum size.
        """
        with self.assertRaisesRegex(ValueError, "drill"):
            Pad(Pin.A, Point(0, 0), 1, 1, kind=PadKind.THROUGH_HOLE, drill_mm=1.2)

    def test_paste_openings_may_reach_to_the_edge_of_the_pad(self) -> None:
        # The edge of this one is at 0.075 + 0.65 / 2 mm, a rounding error past 0.4 mm.
        opening = PasteOpening(Point(0, 0.075), 0.25, 0.65)
        pad = Pad(Pin.A, Point(5, 5), 0.3, 0.8, paste_openings=(opening,))
        self.assertEqual(pad.paste_openings, (opening,))

    def test_paste_openings_beside_the_copper_are_rejected(self) -> None:
        """Paste between two contacts joins them with solder."""
        for name, opening in (
            ("too wide", PasteOpening(Point(0, 0), 0.31, 0.65)),
            ("moved", PasteOpening(Point(0, 0.08), 0.25, 0.65)),
            ("measured from the package", PasteOpening(Point(5, 5), 0.25, 0.65)),
        ):
            with self.subTest(name), self.assertRaisesRegex(ValueError, "on its pad"):
                Pad(Pin.A, Point(5, 5), 0.3, 0.8, paste_openings=(opening,))

    def test_only_a_pad_that_takes_paste_has_paste_openings(self) -> None:
        opening = (PasteOpening(Point(0, 0), 0.5, 0.5),)
        with self.assertRaisesRegex(ValueError, "surface pad with solder paste"):
            Pad(Pin.A, Point(0, 0), 1, 1, paste=False, paste_openings=opening)
        with self.assertRaisesRegex(ValueError, "surface pad with solder paste"):
            Pad(
                Pin.A,
                Point(0, 0),
                1,
                1,
                kind=PadKind.THROUGH_HOLE,
                drill_mm=0.6,
                paste_openings=opening,
            )

    def test_paste_opening_needs_a_size(self) -> None:
        for width, height in ((0, 1), (1, -1), (float("nan"), 1)):
            with (
                self.subTest(width=width, height=height),
                self.assertRaisesRegex(ValueError, "positive"),
            ):
                PasteOpening(Point(0, 0), width, height)

    def test_circle_requires_equal_dimensions(self) -> None:
        """A circle cannot be wider than it is tall or vice versa.

        The assertion proves unequal spans are rejected for the circle enum. It
        does not test oval geometry or the renderer's native shape mapping.
        """
        with self.assertRaisesRegex(ValueError, "circle"):
            Pad(Pin.A, Point(0, 0), 1, 2, shape=PadShape.CIRCLE)

    def test_duplicate_contact_can_have_distinct_physical_number(self) -> None:
        """One logical contact can own multiple distinctly numbered pads.

        The assertion proves an explicit number overrides the pin-label default.
        It does not prove that the two pads are electrically joined in KiCad;
        the component connection and generated net determine that later.
        """
        pad = Pad(Pin.A, Point(0, 0), 1, 1, number="1b")
        # The explicit label, not the logical pin's default "1", reaches KiCad.
        self.assertEqual(pad.physical_number, "1b")

    def test_bad_pad_number_type_is_rejected_cleanly(self) -> None:
        """Runtime callers cannot pass an integer as a KiCad pad identity."""
        with self.assertRaisesRegex(ValueError, "number"):
            Pad(Pin.A, Point(0, 0), 1, 1, number=3)  # type: ignore[arg-type]

    def test_non_numeric_copper_width_is_rejected_cleanly(self) -> None:
        """An invalid dynamic width produces a domain error, not TypeError."""
        with self.assertRaisesRegex(ValueError, "dimensions"):
            Pad(Pin.A, Point(0, 0), "wide", 1)  # type: ignore[arg-type]

    def test_slot_replaces_the_round_drill(self) -> None:
        """Connector shells have flat legs, which need an oblong plated hole."""
        pad = Pad(
            Pin.A,
            Point(0, 0),
            1.0,
            2.1,
            PadKind.THROUGH_HOLE,
            PadShape.OVAL,
            slot_mm=(0.6, 1.7),
        )
        self.assertEqual(pad.hole_mm, (0.6, 1.7))
        self.assertEqual(Pad(Pin.A, Point(0, 0), 1, 1).hole_mm, (0, 0))

    def test_slot_must_leave_copper_on_every_side(self) -> None:
        for slot in ((1.0, 1.7), (0.6, 2.2), (0, 1.7), (float("nan"), 1.7)):
            with self.subTest(slot=slot), self.assertRaisesRegex(ValueError, "drill"):
                Pad(
                    Pin.A,
                    Point(0, 0),
                    1.0,
                    2.1,
                    PadKind.THROUGH_HOLE,
                    PadShape.OVAL,
                    slot_mm=slot,
                )

    def test_hole_cannot_be_both_round_and_oblong(self) -> None:
        with self.assertRaisesRegex(ValueError, "either"):
            Pad(
                Pin.A,
                Point(0, 0),
                1,
                2,
                PadKind.THROUGH_HOLE,
                drill_mm=0.5,
                slot_mm=(0.5, 1),
            )

    def test_surface_pad_has_neither_slot_nor_bare_hole(self) -> None:
        with self.assertRaisesRegex(ValueError, "surface pad"):
            Pad(Pin.A, Point(0, 0), 1, 2, slot_mm=(0.5, 1))
        with self.assertRaisesRegex(ValueError, "unplated"):
            Pad(Pin.A, Point(0, 0), 1, 1, plated=False)

    def test_mask_margin_must_be_a_real_distance(self) -> None:
        for margin in (-0.05, float("nan")):
            with self.subTest(margin), self.assertRaisesRegex(ValueError, "mask"):
                Pad(Pin.A, Point(0, 0), 1, 1, solder_mask_margin_mm=margin)

    def test_unplated_hole_carries_no_copper(self) -> None:
        """Any size beyond the hole, or a square shape, would leave copper behind."""

        def peg(width_mm: float, shape: PadShape) -> Pad[Pin]:
            return Pad(
                Pin.A,
                Point(0, 0),
                width_mm,
                width_mm,
                PadKind.THROUGH_HOLE,
                shape,
                0.65,
                "PEG",
                plated=False,
            )

        self.assertFalse(peg(0.65, PadShape.CIRCLE).plated)
        for width, shape in ((0.9, PadShape.CIRCLE), (0.65, PadShape.RECTANGLE)):
            with (
                self.subTest(width=width, shape=shape),
                self.assertRaisesRegex(ValueError, "sized as its hole"),
            ):
                peg(width, shape)
