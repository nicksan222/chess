"""Negative controls prove native checks detect damaged rendered boards."""

import unittest
from typing import cast

import pcbnew

from pcb.harness import BoardComponent, BoardOutline, Circuit, NoConnect, Placement
from pcb.harness.base.pcbnew.layout import BoardLayout, MountingHole
from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.render.board import render_board
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board
from pcb.harness.base.pcbnew.render.feature_board_test import feature_board, native

from .board import validate_board


class NativeBoardChecksTest(unittest.TestCase):
    def test_unchanged_registry_and_native_board_pass(self) -> None:
        circuit = sample_board()
        validate_board(circuit, render_board(circuit))

    def test_missing_footprint_is_rejected(self) -> None:
        circuit = sample_board()
        board = render_board(circuit)
        board.Remove(next(iter(board.GetFootprints())))
        with self.assertRaisesRegex(ValueError, "footprints.*exactly"):
            validate_board(circuit, board)

    def test_extra_or_duplicate_footprint_is_rejected(self) -> None:
        for reference in ("U1", "EXTRA"):
            with self.subTest(reference=reference):
                circuit = sample_board()
                board = render_board(circuit)
                extra = next(iter(board.GetFootprints())).Duplicate()
                extra.SetReference(reference)
                board.Add(extra)
                with self.assertRaisesRegex(ValueError, "footprints.*exactly"):
                    validate_board(circuit, board)

    def test_missing_or_duplicate_pad_number_is_rejected(self) -> None:
        for number in ("unexpected", "1"):
            with self.subTest(number=number):
                circuit = sample_board()
                board = render_board(circuit)
                pads = {
                    pad.GetNumber(): pad
                    for pad in next(iter(board.GetFootprints())).Pads()
                }
                pads["2"].SetNumber(number)
                with self.assertRaisesRegex(ValueError, "pad coverage"):
                    validate_board(circuit, board)

    def test_pad_assigned_to_another_existing_net_is_rejected(self) -> None:
        circuit = sample_board()
        board = render_board(circuit)
        pads = list(next(iter(board.GetFootprints())).Pads())
        pads[0].SetNet(pads[1].GetNet())
        with self.assertRaisesRegex(ValueError, "wrong or missing net"):
            validate_board(circuit, board)

    def test_courtyard_on_wrong_side_is_rejected(self) -> None:
        circuit = sample_board()
        board = render_board(circuit)
        for edge in next(iter(board.GetFootprints())).GraphicalItems():
            edge.SetLayer(pcbnew.B_CrtYd)
        with self.assertRaisesRegex(ValueError, "four line segments"):
            validate_board(circuit, board)

    def test_crossed_courtyard_with_paired_endpoints_is_rejected(self) -> None:
        circuit = sample_board()
        board = render_board(circuit)
        edges = list(next(iter(board.GetFootprints())).GraphicalItems())
        points = [(edge.GetStart().x, edge.GetStart().y) for edge in edges]
        # A bow tie is closed and has four corners, but crosses itself.
        points = [points[0], points[2], points[1], points[3]]
        for edge, start, end in zip(
            edges, points, points[1:] + points[:1], strict=True
        ):
            edge.SetStart(pcbnew.VECTOR2I(*start))
            edge.SetEnd(pcbnew.VECTOR2I(*end))
        with self.assertRaisesRegex(ValueError, "crossed or disconnected"):
            validate_board(circuit, board)

    def test_closed_courtyard_of_wrong_size_is_rejected(self) -> None:
        circuit = sample_board()
        board = render_board(circuit)
        footprint = next(iter(board.GetFootprints()))
        centre = footprint.GetPosition()
        for edge in footprint.GraphicalItems():
            for getter, setter in (
                (edge.GetStart, edge.SetStart),
                (edge.GetEnd, edge.SetEnd),
            ):
                point = getter()
                setter(
                    pcbnew.VECTOR2I(
                        centre.x + 2 * (point.x - centre.x),
                        centre.y + 2 * (point.y - centre.y),
                    )
                )
        with self.assertRaisesRegex(ValueError, "courtyard differs"):
            validate_board(circuit, board)

    def test_unassigned_pad_is_rejected(self) -> None:
        circuit = sample_board()
        board = render_board(circuit)
        footprint = next(iter(board.GetFootprints()))
        next(iter(footprint.Pads())).SetNet(pcbnew.NETINFO_ITEM(board, "", 0))
        with self.assertRaisesRegex(ValueError, "missing net"):
            validate_board(circuit, board)

    def test_explained_no_connect_passes_but_accidental_net_is_rejected(self) -> None:
        fixture = cast(BoardComponent[Pin], sample_board().components()[0])
        circuit = Circuit(Nets, outline=BoardOutline(20, 10))
        circuit.place(
            BoardComponent,
            reference="U1",
            definition=fixture.definition,
            placement=Placement(0, 0),
            purpose="unused pin fixture",
            pins={Pin.A: Nets.POWER, Pin.B: NoConnect("unused test contact")},
        )
        board = render_board(circuit)
        validate_board(circuit, board)
        pads = {
            pad.GetNumber(): pad for pad in next(iter(board.GetFootprints())).Pads()
        }
        self.assertEqual(pads["2"].GetNetname(), "")
        pads["2"].SetNet(pads["1"].GetNet())
        with self.assertRaisesRegex(ValueError, "wrong or missing net"):
            validate_board(circuit, board)

    def test_pad_without_copper_is_rejected(self) -> None:
        circuit = sample_board()
        board = render_board(circuit)
        pad = next(iter(next(iter(board.GetFootprints())).Pads()))
        pad.SetSize(pcbnew.VECTOR2I(0, 0))
        with self.assertRaisesRegex(ValueError, "no copper"):
            validate_board(circuit, board)

    def test_pad_outside_courtyard_is_rejected(self) -> None:
        circuit = sample_board()
        board = render_board(circuit)
        pad = next(iter(next(iter(board.GetFootprints())).Pads()))
        position = pad.GetPosition()
        pad.SetPosition(pcbnew.VECTOR2I(position.x + pcbnew.FromMM(10), position.y))
        with self.assertRaisesRegex(ValueError, "exceeds courtyard"):
            validate_board(circuit, board)

    def test_open_courtyard_is_rejected(self) -> None:
        circuit = sample_board()
        board = render_board(circuit)
        edge = next(iter(next(iter(board.GetFootprints())).GraphicalItems()))
        edge.SetEnd(pcbnew.VECTOR2I(0, 0))
        with self.assertRaisesRegex(ValueError, "not closed"):
            validate_board(circuit, board)


def layer_set(*layers: int) -> pcbnew.LSET:
    chosen = pcbnew.LSET()
    for layer in layers:
        chosen.AddLayer(layer)
    return chosen


class DamagedFeatureTest(unittest.TestCase):
    """Damage one native item of a board that uses every feature."""

    def setUp(self) -> None:
        self.circuit = feature_board()
        self.board = render_board(self.circuit)

    def footprint(self, reference: str) -> pcbnew.FOOTPRINT:
        footprint = self.board.FindFootprintByReference(reference)
        assert footprint is not None
        return footprint

    def assert_rejected(self, message: str) -> None:
        with self.assertRaisesRegex(ValueError, message):
            validate_board(self.circuit, self.board)

    def test_paste_on_a_bare_test_pad_is_rejected(self) -> None:
        pad = next(iter(self.footprint("TP1").Pads()))
        pad.SetLayerSet(layer_set(pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_Paste))
        self.assert_rejected("TP1/.*copper, mask or paste")

    def test_bottom_part_left_on_top_is_rejected(self) -> None:
        for pad in self.footprint("TP1").Pads():
            pad.SetLayerSet(pad.SMDMask())
        self.assert_rejected("TP1/.*copper, mask or paste")

    def test_moved_resized_or_missing_peg_hole_is_rejected(self) -> None:
        def move(hole: pcbnew.PAD) -> None:
            at = hole.GetPosition()
            hole.SetPosition(pcbnew.VECTOR2I(at.x + pcbnew.FromMM(0.1), at.y))

        def resize(hole: pcbnew.PAD) -> None:
            size = pcbnew.FromMM(0.8)
            hole.SetDrillSize(pcbnew.VECTOR2I(size, size))

        def plate(hole: pcbnew.PAD) -> None:
            hole.SetAttribute(pcbnew.PAD_ATTRIB_PTH)

        for name, damage, message in (
            ("moved", move, "unplated holes"),
            ("resized", resize, "unplated holes"),
            ("plated", plate, "pad coverage"),
        ):
            self.setUp()
            damage(
                next(
                    pad
                    for pad in self.footprint("J1").Pads()
                    if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
                )
            )
            with self.subTest(name):
                self.assert_rejected(f"J1.*{message}")

    def test_moved_resized_missing_or_extra_paste_opening_is_rejected(self) -> None:
        def move(opening: pcbnew.PAD) -> None:
            at = opening.GetPosition()
            opening.SetPosition(pcbnew.VECTOR2I(at.x + pcbnew.FromMM(0.05), at.y))

        def resize(opening: pcbnew.PAD) -> None:
            opening.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(1), pcbnew.FromMM(0.6)))

        def remove(opening: pcbnew.PAD) -> None:
            opening.SetLayerSet(layer_set(pcbnew.B_Cu))
            opening.SetNumber("1")

        def turn_over(opening: pcbnew.PAD) -> None:
            opening.SetLayerSet(layer_set(pcbnew.F_Paste))

        def repeat(opening: pcbnew.PAD) -> None:
            opening.GetParentFootprint().Add(pcbnew.PAD(opening))

        for name, damage, message in (
            ("moved", move, "paste openings"),
            ("resized", resize, "paste openings"),
            ("replaced by copper", remove, "pad coverage"),
            ("on the other face", turn_over, "paste openings"),
            ("repeated", repeat, "paste openings"),
        ):
            self.setUp()
            damage(
                next(pad for pad in self.footprint("U1").Pads() if pad.IsAperturePad())
            )
            with self.subTest(name):
                self.assert_rejected(f"U1.*{message}")

    def test_paste_over_the_whole_pad_is_rejected_where_it_has_openings(self) -> None:
        pad = next(pad for pad in self.footprint("U1").Pads() if pad.GetNumber() == "1")
        pad.SetLayerSet(layer_set(pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_Paste))
        self.assert_rejected("U1/1.*copper, mask or paste")

    def test_shell_leg_covered_by_mask_is_rejected(self) -> None:
        shell = next(
            pad for pad in self.footprint("J1").Pads() if pad.GetNumber() == "SH1"
        )
        shell.SetLayerSet(pcbnew.LSET.AllCuMask(6))
        self.assert_rejected("J1/SH1.*copper, mask or paste")

    def test_moved_screw_hole_or_alignment_mark_is_rejected(self) -> None:
        for reference in ("H1", "FID1", "FID2"):
            self.setUp()
            (pad,) = self.footprint(reference).Pads()
            at = pad.GetPosition()
            pad.SetPosition(pcbnew.VECTOR2I(at.x, at.y + pcbnew.FromMM(0.1)))
            with self.subTest(reference):
                self.assert_rejected(f"{reference}.*differs from declaration")

    def test_screw_holes_without_an_outline_cannot_be_checked(self) -> None:
        """Their places are measured from the centre of the outline."""
        circuit = Circuit(Nets)
        circuit.layout = BoardLayout(holes=(MountingHole("H1", Point(0, 0), 2.7),))
        board = pcbnew.BOARD()
        screw = pcbnew.FOOTPRINT(board)
        screw.SetReference("H1")
        board.Add(screw)
        with self.assertRaisesRegex(ValueError, "need a board outline"):
            validate_board(circuit, board)

    def test_alignment_mark_of_another_size_is_rejected(self) -> None:
        def shrink(pad: pcbnew.PAD) -> None:
            size = pcbnew.FromMM(0.9)
            pad.SetSize(pcbnew.VECTOR2I(size, size))

        def narrow_opening(pad: pcbnew.PAD) -> None:
            pad.SetLocalSolderMaskMargin(pcbnew.FromMM(0.4))

        for name, damage in (("copper", shrink), ("mask", narrow_opening)):
            self.setUp()
            damage(next(iter(self.footprint("FID2").Pads())))
            with self.subTest(name):
                self.assert_rejected("FID2.*alignment mark")

    def test_alignment_mark_with_paste_or_covered_by_mask_is_rejected(self) -> None:
        for name, layers in (
            ("covered", (pcbnew.F_Cu,)),
            ("pasted", (pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_Paste)),
            ("wrong face", (pcbnew.B_Cu, pcbnew.B_Mask)),
        ):
            self.setUp()
            (pad,) = self.footprint("FID1").Pads()
            pad.SetLayerSet(layer_set(*layers))
            with self.subTest(name):
                self.assert_rejected("FID1.*alignment mark")

    def test_reference_across_any_exposed_pad_is_rejected(self) -> None:
        """The pad may belong to another part."""
        text = self.footprint("C1").Reference()
        for owner in ("C1", "J1", "FID1"):
            text.SetPosition(next(iter(self.footprint(owner).Pads())).GetPosition())
            with self.subTest(owner):
                self.assert_rejected(f"C1: top reference text crosses pad {owner}/")

    def test_reference_in_the_mask_opening_around_a_mark_is_rejected(self) -> None:
        """The opening of a mark ends 1 mm from its centre, its copper at 0.5 mm."""
        text = self.footprint("C1").Reference()
        text.SetPosition(native(-24, 6.6))
        validate_board(self.circuit, self.board)
        text.SetPosition(native(-24, 6.35))
        self.assert_rejected("C1: top reference text crosses pad FID1/")

    def test_reference_with_no_board_under_it_is_rejected(self) -> None:
        """KiCad reports text across an edge, but not text inside an opening."""
        text = self.footprint("C1").Reference()
        for name, x_mm, y_mm in (("opening", -10, 0), ("outside", 40, 0)):
            text.SetPosition(native(x_mm, y_mm))
            with self.subTest(name):
                self.assert_rejected("C1: reference text must lie on the board")

    def test_reference_on_the_other_face_does_not_cover_a_pad(self) -> None:
        bottom_pad = next(iter(self.footprint("TP1").Pads()))
        self.footprint("C1").Reference().SetPosition(bottom_pad.GetPosition())
        validate_board(self.circuit, self.board)
