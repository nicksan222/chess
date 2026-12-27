"""A test pad is a flat copper disc without paste, on the face it is placed on."""

import unittest

import pcbnew

from pcb.harness import Circuit, Net, PinRole, Placement, Side
from pcb.harness.base.pcbnew.render.board import render_board

from .copper_test_pad import COPPER_TEST_PAD_DEFINITION, CopperTestPad, CopperTestPadPin
from .strip_fixture import BOARD


class Nets(Net):
    SUPPLY = "+5V"


def board(side: Side = Side.TOP) -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BOARD)
    circuit.place(
        CopperTestPad,
        reference="TP1",
        placement=Placement(0, 0, side=side),
        purpose="measure the supply",
        net=Nets.SUPPLY,
    )
    return circuit


class CopperTestPadTest(unittest.TestCase):
    def test_it_is_a_disc_with_a_mask_opening_and_no_paste(self) -> None:
        for side, copper, mask, paste in (
            (Side.TOP, pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_Paste),
            (Side.BOTTOM, pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_Paste),
        ):
            with self.subTest(side=side):
                footprint = render_board(board(side)).FindFootprintByReference("TP1")
                assert footprint is not None
                (pad,) = footprint.Pads()
                self.assertEqual(pad.GetShape(), pcbnew.PAD_SHAPE_CIRCLE)
                self.assertEqual(pcbnew.ToMM(pad.GetSize().x), 1.5)
                self.assertEqual(pad.GetNetname(), "+5V")
                self.assertTrue(pad.IsOnLayer(copper))
                self.assertTrue(pad.IsOnLayer(mask))
                self.assertFalse(pad.IsOnLayer(paste))

    def test_the_pad_belongs_to_the_board_and_its_reference_is_printed(self) -> None:
        definition = COPPER_TEST_PAD_DEFINITION
        self.assertTrue(definition.bare_copper)
        self.assertEqual(definition.pin_roles, {CopperTestPadPin.PAD: PinRole.PASSIVE})
        self.assertIsNotNone(definition.markings.reference_at)
