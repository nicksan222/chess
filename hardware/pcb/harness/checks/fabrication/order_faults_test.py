"""Mistakes in the drill, mask, paste, print and outline files and both lists are noticed.

The files are those of a small real export, whose untouched state passes elsewhere. The
numbers in the comments are places on the sample board.
"""

import unittest

from .spoiled_files_test import (
    BARE,
    BOTTOM_LEGEND,
    BOTTOM_MASK,
    EDGE,
    LEGEND,
    MASK,
    PARTS,
    PASTE,
    PLATED,
    POSITIONS,
    Faults,
    SpoiledFiles,
    both,
    exchanged,
    replaced,
)

# The opening of R1.1, of 1 x 1 mm. What follows it has the same size.
SQUARE_OPENING = "X9500000Y-11000000D03"

HOLE_FAULTS: Faults = {
    "via is missing": (
        replaced(PLATED, r"X9\.5Y-12\.2\n", ""),
        r"^\+5V is in 2 pieces: R1.1 on the smallest$",
    ),
    "leg has no hole": (
        replaced(PLATED, r"X30\.0Y-43\.75\n", ""),
        "J3.2: 0 holes instead of one",
    ),
    "holes for legs are too small": (
        replaced(PLATED, r"C0\.900", "C0.800"),
        r"J3: is drilled 2 of 0.8 x 0.8 mm plated, but its drawing asks for 2 of 0.9",
    ),
    "vias are drilled too wide": (
        replaced(PLATED, r"C0\.300", "C0.500"),
        "the via at .*: the hole is 0.5 x 0.5 mm plated .*, not 0.3 x 0.3 mm",
    ),
    "slot is a round hole": (
        replaced(PLATED, r"X13\.75Y-58\.95G85X13\.75Y-58\.65", "X13.75Y-58.8"),
        "J2: is drilled 1 of 0.9 x 0.9 mm plated, but .* 1 of 0.9 x 1.2 mm plated",
    ),
    "drill file is shifted": (
        replaced(PLATED, r"X(\d+)\.", r"X1\1."),
        "J1.1: 0 holes instead of one",
    ),
    "drill file is mirrored": (
        replaced(PLATED, r"X(\d)", r"X-\1"),
        "J1.1: 0 holes instead of one",
    ),
    "plated and bare holes are exchanged": (
        exchanged(PLATED, BARE),
        "J1.1: the hole is 0.9 x 0.9 mm bare",
    ),
    "bare hole that nobody wants": (
        replaced(BARE, r"X20\.0Y-5\.0", "X20.0Y-5.0\nX5.0Y-5.0"),
        "a hole that nobody wants: 4.2 x 4.2 mm bare",
    ),
    "screw hole runs into copper": (
        replaced(BARE, r"X20\.0Y-5\.0", "X20.0Y-5.0\nX9.0Y-14.0"),
        r"F_Cu.gbr: the flash at \(9.500, 12.200\) mm is -\d.\d+ mm from the bare hole",
    ),
    "two holes meet": (
        replaced(PLATED, r"X9\.5Y-12\.2", "X9.5Y-12.2\nX9.8Y-12.2"),
        "0.000 mm between two holes",
    ),
}

SOLDER_FAULTS: Faults = {
    "mask covers the pads": (
        replaced(MASK, r"X\d+Y-\d+D03\*", ""),
        "F_Mask.gbr: nothing at R1.1",
    ),
    "openings are much too wide": (
        replaced(MASK, r"R,1\.000000X1\.000000", "R,1.500000X1.500000"),
        "F_Mask.gbr: R1.1 is 1.500 x 1.500 mm, not 1.000 x 1.000 mm",
    ),
    "opening shows a via": (
        replaced(MASK, SQUARE_OPENING, "X9500000Y-11800000D03"),
        r"solder can run into the via at \(9.500, 12.200\) mm",
    ),
    "two openings almost meet": (
        # The opening of R1.2 ends at x = 10.5 mm and the new one starts at 10.55 mm.
        replaced(MASK, SQUARE_OPENING, r"\g<0>*X11050000Y-9000000D03"),
        r"only 0.050 mm of mask between the openings",
    ),
    "opening shows foreign copper": (
        # The new opening is 1 mm wide, and the pad R1.2 ends at x = 10.5 mm.
        replaced(MASK, SQUARE_OPENING, r"\g<0>*X11020000Y-9000000D03"),
        r"the opening at \(11.020, 9.000\) mm comes within 0.020 mm of GND",
    ),
    "masks of both faces are exchanged": (
        exchanged(MASK, BOTTOM_MASK),
        "F_Mask.gbr: nothing at R1.1",
    ),
    "paste is empty": (
        replaced(PASTE, r"X\d+Y-\d+D03\*", ""),
        "F_Paste.gbr: nothing at R1.1",
    ),
    "paste lies on a leg": (
        replaced(PASTE, "M02", "X30000000Y-43750000D03*M02"),
        r"F_Paste.gbr: nobody wants what is at \(30.000, 43.750\) mm",
    ),
}

LEGEND_FAULTS: Faults = {
    "prints of both faces are exchanged": (
        exchanged(LEGEND, BOTTOM_LEGEND),
        r"F_Silkscreen.gbr: no dot at pin 1 of R1, \(10.600, 11.000\) mm",
    ),
    "plus sign is missing": (
        replaced(BOTTOM_LEGEND, r"X8300000Y.*?(G04 #@! TO.C,R3)", r"\1"),
        r"B_Silkscreen.gbr: no plus sign of C1, \(8.800, 31.250\) mm",
    ),
}

EDGE_FAULTS: Faults = {
    "opening is not cut out": (
        replaced(EDGE, r"X6000000Y-42500000D02.*?(X40000000Y0D02)", r"\1"),
        r"Edge_Cuts.gbr: 0 cuts of 8 x 8 mm around \(10.000, 45.000\) mm",
    ),
    "corners of the opening are sharp": (
        replaced(
            EDGE,
            r"X6000000Y-42500000D02.*?(X40000000Y0D02)",
            r"X6000000Y-41000000D02*X14000000Y-41000000D01*X14000000Y-49000000D01*"
            r"X6000000Y-49000000D01*X6000000Y-41000000D01*\1",
        ),
        "0 cuts of 8 x 8 mm",
    ),
    "board is too short": (
        replaced(EDGE, "Y-60000000", "Y-59000000"),
        r"0 cuts of 40 x 60 mm around \(20.000, 30.000\) mm",
    ),
    "cut that nobody wants": (
        replaced(
            EDGE,
            "M02",
            "X30000000Y-20000000D02*X32000000Y-20000000D01*X32000000Y-22000000D01*"
            "X30000000Y-20000000D01*M02",
        ),
        "nobody wants the cut at",
    ),
}

LIST_FAULTS: Faults = {
    "wrong part is bought": (
        # The shop draws the plug the other way round, so its pins change places.
        replaced(PARTS, "C109066", "C158012"),
        r"\+5V is in 2 pieces: C1.1 on the smallest",
    ),
    "part is turned round": (
        replaced(POSITIONS, r"(R1,[^,]*,[^,]*,Top,)90\.00", r"\g<1>270.00"),
        r"these nets touch: \+5V, GND",
    ),
    "part is moved": (
        replaced(POSITIONS, r"R1,9\.7500", "R1,9.8500"),
        "F_Cu.gbr: nothing at R1.1",
    ),
    "part is on the wrong side": (
        replaced(POSITIONS, r"(R1,[^,]*,[^,]*,)Top", r"\1Bottom"),
        "B_Cu.gbr: nothing at R1.1",
    ),
    "part belongs to another board": (
        both(replaced(POSITIONS, "R1,", "R9,"), replaced(PARTS, "R1,", "R9,")),
        "R9.1: the circuit has no such pin",
    ),
    "part is missing": (
        replaced(POSITIONS, r"R1,[^\n]*\n", ""),
        r"R1.1: no part in positions.csv brings this pin",
    ),
}
# These are so wrong that the comparison stops before it has any findings.
UNREADABLE: Faults = {
    "outline branches": (
        replaced(EDGE, r"D10\*\n", "D10*X40000000Y0D02*X30000000Y-9000000D01*"),
        r"the outline goes on in 2 lines at \(40.000, 0.000\) mm",
    ),
    "plated holes are called bare": (
        replaced(PLATED, "Plated,1,4,PTH", "NonPlated,1,4,NPTH"),
        "PTH.drl: holds holes of the other kind",
    ),
    "outline is open": (
        replaced(EDGE, r"X40000000Y0D02\*\nX40000000Y-60000000D01\*", ""),
        "the outline goes on in 0 lines",
    ),
    "files are swapped with their notes": (
        replaced(MASK, "Soldermask,Top", "Paste,Top"),
        "F_Mask.gbr: is Paste,Top, not Soldermask,Top",
    ),
    "code that nobody ordered": (
        replaced(PARTS, "C109066", "C1"),
        "C1: no part of the board has C1",
    ),
}


class OrderFaultsTest(SpoiledFiles):
    def test_every_mistake_in_the_holes_is_noticed(self) -> None:
        self.assert_all_noticed(HOLE_FAULTS)

    def test_every_mistake_in_mask_and_paste_is_noticed(self) -> None:
        self.assert_all_noticed(SOLDER_FAULTS)

    def test_every_missing_mark_in_the_print_is_noticed(self) -> None:
        self.assert_all_noticed(LEGEND_FAULTS)

    def test_every_mistake_in_the_outline_is_noticed(self) -> None:
        self.assert_all_noticed(EDGE_FAULTS)

    def test_every_mistake_in_the_lists_for_the_assembler_is_noticed(self) -> None:
        self.assert_all_noticed(LIST_FAULTS)

    def test_pad_that_two_contacts_share_may_have_two_openings(self) -> None:
        """A USB-C socket has such pads, and KiCad prints the opening for each contact."""
        twice = replaced(MASK, SQUARE_OPENING, r"\g<0>*\n\g<0>")
        self.assertEqual(self.spoiled(twice).findings, ())

    def test_files_that_make_no_sense_stop_the_comparison(self) -> None:
        for name, (edit, message) in UNREADABLE.items():
            with self.subTest(name), self.assertRaisesRegex(ValueError, message):
                self.spoiled(edit)


if __name__ == "__main__":
    unittest.main()
