"""The assembly owns three printed parts, the circuit board and every bought part."""

import tempfile
import unittest
from pathlib import Path

from cad.board.board import Board
from cad.board.tests.stand_in_board import stand_in_snapshot
from cad.components.electronics.off_board import off_board_parts
from shared import dimensions
from shared.electronics.references import ComponentReference


class BoardTest(unittest.TestCase):
    def test_case_plate_and_hatch_cover_are_printed(self) -> None:
        board = Board(stand_in_snapshot())
        self.assertEqual(
            {part.reference: part.output_name for part in board.printable_components()},
            {
                "Printable_Board_Case": "board-case",
                "Printable_Tile_Plate": "tile-plate",
                "Printable_Hatch_Cover": "hatch-cover",
            },
        )

    def test_every_part_is_there_once(self) -> None:
        board = Board(stand_in_snapshot())
        self.assertEqual(
            [part.reference for part in board.components()],
            [
                *(part.reference for part in board.printable_components()),
                "PCB_Assembly",
                *(part.reference for part in off_board_parts()),
            ],
        )

    def test_the_parts_under_a_square_are_found_by_its_name(self) -> None:
        board = Board(stand_in_snapshot())
        self.assertEqual((len(board.sensors), len(board.leds)), (64, 64))
        square = dimensions.BOARD_SQUARES.by_name("H8")
        self.assertEqual(board.sensors["H8"].position_mm, square.hall_position_mm)
        self.assertEqual(board.leds["H8"].position_mm, square.led_position_mm)

    def test_the_parts_list_is_read_from_beside_the_model(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "chess-board.glb"
            stand_in_snapshot().write(source.with_name("pcb-components.json"))
            board = Board(source=source)
        self.assertEqual(board.pcb.source, source)
        self.assertEqual(board.pcb_definition, stand_in_snapshot())

    def test_another_supported_pi_can_be_fitted(self) -> None:
        board = Board(stand_in_snapshot(), model=dimensions.PI_ZERO_2W)
        names = {name for part in board.off_board for name in part.object_names}
        self.assertIn("Proxy_Host_Board_connectors_and_processor", names)
        self.assertNotIn("Proxy_Host_Board_USB_and_Ethernet_sockets", names)


class StandInBoardTest(unittest.TestCase):
    def test_it_holds_every_part_whose_place_the_contract_knows(self) -> None:
        snapshot = stand_in_snapshot()
        parts = {part.reference: part for part in snapshot.parts}
        bought = {
            reference.value: placement
            for reference, placement in dimensions.STRIP_PLACEMENTS.items()
            if placement.part is not None
        }
        # Sensor, its capacitor and LED under every square, and the expanders.
        self.assertEqual(len(parts), len(bought) + 3 * 64 + 8)
        for reference, placement in bought.items():
            with self.subTest(reference=reference):
                part = parts[reference]
                self.assertEqual(part.position_mm, placement.centre_mm)
                self.assertEqual(part.rotation_degrees, placement.rotation_degrees)
                self.assertEqual(part.bottom, placement.bottom)
        self.assertNotIn(ComponentReference.UART_PADS.value, parts)
        self.assertEqual(
            snapshot.host_header, ComponentReference.HOST_GPIO_HEADER.value
        )


if __name__ == "__main__":
    unittest.main()
