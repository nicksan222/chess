"""Repeated placements remain separate, individually selectable components."""

import unittest
from dataclasses import replace

from pcb.board.board import Board
from pcb.board.wiring.sensing import sense_copper
from shared.electronics.hall_sensor import HallSensorPin
from shared.electronics.references import ComponentReference


class InstancesTest(unittest.TestCase):
    def test_sensor_selection_reads_its_own_pin_map(self) -> None:
        board = Board()
        first, last = board.sensors["A1"], board.sensors["H8"]
        self.assertIsNot(first, last)
        self.assertIs(board.sensor("A1"), first)
        self.assertIs(first.definition, last.definition)
        self.assertNotEqual(
            first.net(HallSensorPin.ACTIVE_LOW_OUTPUT),
            last.net(HallSensorPin.ACTIVE_LOW_OUTPUT),
        )
        self.assertIn(first, board.components())
        self.assertIn(last, board.components())
        self.assertIsNot(board.sensor_bypasses["A1"], board.sensor_bypasses["H8"])
        five_volts = board.strip_parts[ComponentReference.FIVE_VOLT_BULK]
        leds = board.strip_parts[ComponentReference.LED_BULK]
        self.assertIs(five_volts.definition, leds.definition)
        self.assertNotEqual(five_volts.reference, leds.reference)

    def test_every_sensor_has_copper_of_its_own(self) -> None:
        board = Board()
        target = board.sensors["A1"].net(HallSensorPin.ACTIVE_LOW_OUTPUT)
        neighbour = board.sensors["B1"].net(HallSensorPin.ACTIVE_LOW_OUTPUT)
        paths = {path.net: path for path in sense_copper(board).paths}
        paths[target] = replace(paths[target], width_mm=0.4)
        self.assertEqual(paths[neighbour].width_mm, 0.31)
        self.assertEqual(
            board.sensors["A1"].net(HallSensorPin.ACTIVE_LOW_OUTPUT), target
        )

    def test_unknown_square_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "unknown square"):
            Board().sensor("Z9")
