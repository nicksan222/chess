"""Mistakes in the drill, mask, paste, print and outline files are noticed, and those in
both lists and the order note.

The files are those of a small real export, whose untouched state passes elsewhere. The
numbers in the comments are places on the sample board.
"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pcb.harness.base.pcbnew.land_pattern import LandPattern
from pcb.harness.base.pcbnew.point import Point

from .comparison import compare
from .sample_files_test import FACTS, NAME, export_sample, sample_board, write_sample
from .spoiled_files_test import (
    BARE,
    BOTTOM_LEGEND,
    BOTTOM_MASK,
    EDGE,
    LEGEND,
    MASK,
    NOTE,
    PARTS,
    PASTE,
    PLATED,
    POSITIONS,
    Edit,
    Faults,
    SpoiledFiles,
    both,
    exchanged,
    replaced,
)


def _turned(reference: str, degrees: str) -> Edit:
    """Give one part another angle in the list of positions."""
    return replaced(
        POSITIONS, rf"({reference},[^\n]*?,(?:Top|Bottom),)[\d.]+", rf"\g<1>{degrees}"
    )


def _area(left: int, upper: int, right: int, lower: int) -> str:
    """A filled rectangle, in millimetres from the upper left corner of the board."""
    corners = ((left, upper), (right, upper), (right, lower), (left, lower))
    start, *others = (f"X{x}000000Y-{y}000000" for x, y in (*corners, corners[0]))
    return f"G36*{start}D02*{''.join(f'{place}D01*' for place in others)}G37*"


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
    "piece of paste is missing": (
        # The first of the two openings on R1.1. It is 0.4 x 0.3 mm, and R1 is turned.
        replaced(PASTE, r"X9250000Y-11200000D03\*", ""),
        "F_Paste.gbr: nothing at R1.1",
    ),
    "paste covers the whole pad": (
        replaced(PASTE, r"R,0\.300000X0\.400000", "R,1.000000X1.000000"),
        "F_Paste.gbr: R1.1 is 1.000 x 1.000 mm, not 0.300 x 0.400 mm",
    ),
    "paste lies on a leg": (
        replaced(PASTE, "M02", "X30000000Y-43750000D03*M02"),
        r"F_Paste.gbr: nobody wants what is at \(30.000, 43.750\) mm",
    ),
    "paste is round where a rectangle is wanted": (
        # It fits into the same rectangle, and has 13 % less paste.
        replaced(PASTE, r"R,(0\.300000X0\.400000)", r"O,\1"),
        r"F_Paste.gbr: R1.1 has another shape in its 0.300 x 0.400 mm",
    ),
    "paste runs across a whole part": (
        replaced(PASTE, "M02", f"{_area(8, 8, 12, 12)}M02"),
        r"F_Paste.gbr: nobody wants the area at \(8.000, 8.000\) mm",
    ),
    "paste is drawn as a line": (
        replaced(
            PASTE,
            "M02",
            "%ADD99C,0.300000*%D99*X9000000Y-9000000D02*X9000000Y-9500000D01*M02",
        ),
        r"F_Paste.gbr: nobody wants the line at \(9.000, 9.000\) mm",
    ),
    "mask is open where nothing is soldered": (
        replaced(MASK, "M02", f"{_area(2, 50, 4, 52)}M02"),
        r"F_Mask.gbr: nobody wants the area at \(2.000, 50.000\) mm",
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
    "all ink is taken away again": (
        replaced(LEGEND, "M02", f"%LPC*%{_area(0, 0, 40, 60)}M02"),
        r"F_Silkscreen.gbr: no dot at pin 1 of R1, \(10.600, 11.000\) mm",
    ),
    "one mark is taken away again": (
        replaced(LEGEND, "M02", f"%LPC*%{_area(10, 10, 11, 12)}M02"),
        r"F_Silkscreen.gbr: no dot at pin 1 of R1, \(10.600, 11.000\) mm",
    ),
}

NOTE_FAULTS: Faults = {
    "board has another size": (
        replaced(NOTE, "Size: 40 x 60 mm", "Size: 40 x 61 mm"),
        "says 'Size: 40 x 61 mm', not 'Size: 40 x 60 mm'",
    ),
    "board is half as thick on the form": (
        replaced(NOTE, "Thickness: 1.6 mm", "Thickness: 0.8 mm"),
        r"not 'Thickness: 1.6 mm on the form \(this stack is 1.55 mm finished\)'",
    ),
    "stack has another thickness": (
        replaced(NOTE, "is 1.55 mm", "is 0.80 mm"),
        r"not 'Thickness: 1.6 mm on the form \(this stack is 1.55 mm finished\)'",
    ),
    "board has more layers": (
        replaced(NOTE, "Layers: 4", "Layers: 6"),
        "not 'Layers: 4, top to bottom F.Cu, In1.Cu, In2.Cu, B.Cu'",
    ),
    "inner layers are exchanged": (
        replaced(NOTE, "In1.Cu, In2.Cu", "In2.Cu, In1.Cu"),
        "not 'Layers: 4, top to bottom F.Cu, In1.Cu, In2.Cu, B.Cu'",
    ),
    "copper has other weights": (
        replaced(NOTE, "1 oz outside, 0.5 oz inside", "2 oz outside, 1 oz inside"),
        "not 'Copper: 1 oz outside, 0.5 oz inside'",
    ),
    "finish is another one": (
        replaced(NOTE, "ENIG", "HASL"),
        "says 'Surface finish: HASL', not 'Surface finish: ENIG'",
    ),
    "finish is missing": (
        replaced(NOTE, r"Surface finish: ENIG\n", ""),
        "says 'nothing', not 'Surface finish: ENIG'",
    ),
    "note names two finishes": (
        replaced(NOTE, "ENIG", "ENIG\nSurface finish: HASL"),
        "says 'Surface finish: ENIG and Surface finish: HASL'",
    ),
    "solder mask has another colour": (
        replaced(NOTE, "Green", "Black"),
        "not 'Solder mask: Green'",
    ),
    "sheet has another thickness": (
        replaced(NOTE, "In1.Cu: 0.0175 mm", "In1.Cu: 0.035 mm"),
        "but the stack has '- In1.Cu: 0.0175 mm, copper'",
    ),
    "sheet has another material": (
        replaced(NOTE, "1.045 mm, FR4", "1.045 mm, 7628"),
        "but the stack has '- Core: 1.045 mm, FR4, Dk 4.6'",
    ),
    "sheet is missing": (
        replaced(NOTE, r"- Prepreg 1: [^\n]*\n", ""),
        "but the stack has '- Prepreg 1: 0.2 mm, 7628, Dk 4.4'",
    ),
    "stack has one sheet too many": (
        replaced(NOTE, r"- B.Cu: [^\n]*\n", r"\g<0>\g<0>"),
        "says '- B.Cu: 0.035 mm, copper', but the stack has None",
    ),
    "line that a person wrote down is missing": (
        replaced(NOTE, r"A1 to H8 are squares.\n", ""),
        "says 'nothing', not 'A1 to H8 are squares.'",
    ),
    "nobody asks for photos of the first board": (
        replaced(NOTE, r"send photos[^\n]*\n", ""),
        "says 'nothing', not 'send photos of both sides of the first board",
    ),
    "rails stay on the board": (
        replaced(NOTE, ", and remove them after assembly", ""),
        "not 'Please add the rails yourself, and remove them after assembly: the board",
    ),
    "rails are on the other sides": (
        replaced(NOTE, "left and right seen", "upper and lower seen"),
        "not 'Edge rails: on the two 60 mm sides, left and right seen from above'",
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
        # Both have two legs with the same pitch, so the copper cannot tell them apart.
        both(
            replaced(PARTS, r",16ZLH470MEFC8X11\.5,", ",B2B-XH-A(LF)(SN),"),
            replaced(POSITIONS, r"(C1,.*?,)16ZLH470MEFC8X11\.5", r"\1B2B-XH-A(LF)(SN)"),
        ),
        r"C1: the lists order B2B-XH-A.* but the circuit has 16ZLH470MEFC8X11\.5",
    ),
    "part is turned by a quarter": (
        _turned("R1", "180.00"),
        "F_Cu.gbr: nothing at R1.1",
    ),
    "part is turned round": (
        _turned("R1", "270.00"),
        r"these nets touch: \+5V, GND",
    ),
    "underside part is turned by a quarter": (
        _turned("R3", "90.00"),
        "B_Cu.gbr: nothing at R3.1",
    ),
    "underside part is turned round": (
        _turned("R3", "0.00"),
        r"these nets touch: \+5V, GND",
    ),
    "part is moved": (
        replaced(POSITIONS, r"(R1,[^\n]*?),9\.7500", r"\1,9.8500"),
        "F_Cu.gbr: nothing at R1.1",
    ),
    "part is on the wrong side": (
        replaced(POSITIONS, r"(R1,[^\n]*?,)Top", r"\1Bottom"),
        "B_Cu.gbr: nothing at R1.1",
    ),
    "underside part is on the wrong side": (
        replaced(POSITIONS, r"(R3,[^\n]*?,)Bottom", r"\1Top"),
        "F_Cu.gbr: nothing at R3.1",
    ),
    "part with legs is on the wrong side": (
        # Its holes and rings look the same from both faces.
        replaced(POSITIONS, r"(C1,[^\n]*?,)Bottom", r"\1Top"),
        "C1: positions.csv puts it on the top side, but the circuit on the bottom side",
    ),
    "part belongs to another board": (
        both(replaced(POSITIONS, "R1,", "R9,"), replaced(PARTS, "R1,", "R9,")),
        "R9.1: the circuit has no such pin",
    ),
    "part has no position": (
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
    "product that the board does not have": (
        both(
            replaced(PARTS, r",16ZLH470MEFC8X11\.5,", ",C1206,"),
            replaced(POSITIONS, r"16ZLH470MEFC8X11\.5", "C1206"),
        ),
        "C1: the board has no C1206",
    ),
    "lists name different products": (
        replaced(PARTS, r",16ZLH470MEFC8X11\.5,", ",B2B-XH-A(LF)(SN),"),
        "C1: positions.csv places 16ZLH470MEFC8X11.5, but assembly-bom.csv orders B2B",
    ),
    "part is not on the parts list": (
        replaced(PARTS, r"\d+,C1,[^\n]*\n", ""),
        "C1: .* assembly-bom.csv orders nothing",
    ),
}


class OrderFaultsTest(SpoiledFiles):
    def test_every_mistake_in_the_holes_is_noticed(self) -> None:
        self.assert_all_noticed(HOLE_FAULTS)

    def test_every_mistake_in_mask_and_paste_is_noticed(self) -> None:
        self.assert_all_noticed(SOLDER_FAULTS)

    def test_every_missing_mark_in_the_print_is_noticed(self) -> None:
        self.assert_all_noticed(LEGEND_FAULTS)

    def test_every_mistake_in_the_order_note_is_noticed(self) -> None:
        self.assert_all_noticed(NOTE_FAULTS)

    def test_every_mistake_in_the_outline_is_noticed(self) -> None:
        self.assert_all_noticed(EDGE_FAULTS)

    def test_every_mistake_in_the_lists_for_the_assembler_is_noticed(self) -> None:
        self.assert_all_noticed(LIST_FAULTS)

    def test_wrong_middle_of_the_pads_is_noticed(self) -> None:
        """The exporter moves every part by this property, so the checker must not use it."""
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(LandPattern, "middle", Point(5, 3)),
        ):
            write_sample(export_sample(Path(directory)), Path(directory))
            findings = compare(sample_board(), FACTS, Path(directory), NAME).findings
        for finding in ("F_Cu.gbr: nothing at R1.1", "B_Cu.gbr: nothing at R3.1"):
            self.assertTrue(any(finding in found for found in findings), findings)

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
