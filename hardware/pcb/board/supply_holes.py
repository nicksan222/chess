"""No via and no plated pin of a supply gets hot, whatever its neighbours leave it to carry.

`copper_checks.py` runs these limits with its own, which judge the voltage that a supply
loses. That voltage hardly changes when some of several vias are missing, but the ones that
are left then carry far more.

A hole may get 25 K warmer than the board. No sheet says so: it is a choice between the 19 K
of the warmest hole of this board, at the socket, and the 42 K that the vias behind the input
switch reach when two of the eight are left.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pcbnew

from pcb.components.connectors.usb_c_receptacle_16_pin import UsbCReceptaclePin
from pcb.harness import Endpoint
from pcb.harness.checks.pcbnew.hole_currents import hole_currents
from shared.components.screen_fuse import SCREEN_FUSE_TRIP_AMPS
from shared.electronics.references import ComponentReference as Ref

from .nets import BoardNet
from .power.contract import resistance
from .power.led_supply import led_limit_amps
from .power.supply import PATH_AMPS, SENSOR_AMPS
from .stackup import COPPER_MM

if TYPE_CHECKING:
    from .board import Board

MOST_RISE_KELVIN = 25.0
# Half of this makes the warmest via 1 K cooler.
CELL_MM = 1.0
# What the fuse of the screen carries before it is sure to trip.
SCREEN_AMPS = SCREEN_FUSE_TRIP_AMPS


@dataclass(frozen=True)
class HoleLimit:
    """One way of a supply, with the current that enters it at each pin."""

    name: str
    net: BoardNet
    amps: tuple[tuple[Endpoint, float], ...]

    def check(self, board: pcbnew.BOARD) -> str:
        holes = hole_currents(board, self.net, dict(self.amps), COPPER_MM, CELL_MM)
        warmest = max(holes, key=lambda hole: hole.rise_kelvin)
        text = (
            f"{self.name} warms the hole at {warmest.place} with {warmest.amps:.2f} A "
            f"by {warmest.rise_kelvin:.1f} K of {MOST_RISE_KELVIN:.1f} K allowed"
        )
        if warmest.rise_kelvin > MOST_RISE_KELVIN:
            raise ValueError(text)
        return text


def hole_limits(board: Board) -> tuple[HoleLimit, ...]:
    """Every supply at the most that its fuse, its switch or its parts let through."""
    header = board.host_header.reference
    leds = {led.reference for led in board.leds.values()}
    three_volts = BoardNet.THREE_VOLTS_THREE
    sensing = {pin.reference for pin in board.net_members(three_volts)}
    sensing -= {header}
    led_amps = led_limit_amps(resistance(Ref.LED_SWITCH_LIMIT)).maximum
    return (
        HoleLimit(
            "VBUS from the socket to the input switch",
            BoardNet.VBUS,
            (
                *_shares(board, BoardNet.VBUS, {Ref.POWER_INPUT}, PATH_AMPS),
                *_shares(board, BoardNet.VBUS, {Ref.INPUT_SWITCH}, -PATH_AMPS),
            ),
        ),
        HoleLimit(
            "+5V from the input switch to the Pi",
            BoardNet.FIVE_VOLTS,
            (
                *_shares(board, BoardNet.FIVE_VOLTS, {Ref.INPUT_SWITCH}, PATH_AMPS),
                *_shares(board, BoardNet.FIVE_VOLTS, {header}, -PATH_AMPS),
            ),
        ),
        HoleLimit(
            "+5V from the input switch to the LED switch",
            BoardNet.FIVE_VOLTS,
            (
                *_shares(board, BoardNet.FIVE_VOLTS, {Ref.INPUT_SWITCH}, led_amps),
                *_shares(board, BoardNet.FIVE_VOLTS, {Ref.LED_SWITCH}, -led_amps),
            ),
        ),
        HoleLimit(
            "LED_5V from the switch to the LEDs",
            BoardNet.LED_5V,
            (
                *_shares(board, BoardNet.LED_5V, {Ref.LED_SWITCH}, led_amps),
                *_shares(board, BoardNet.LED_5V, leds, -led_amps),
            ),
        ),
        HoleLimit(
            "+5V from the input switch to the screen",
            BoardNet.FIVE_VOLTS,
            (
                *_shares(board, BoardNet.FIVE_VOLTS, {Ref.INPUT_SWITCH}, SCREEN_AMPS),
                *_shares(board, BoardNet.FIVE_VOLTS, {Ref.DISPLAY_FUSE}, -SCREEN_AMPS),
            ),
        ),
        HoleLimit(
            "the 5 V of the screen from its fuse to the ribbon",
            BoardNet.SCREEN_5V,
            (
                *_shares(board, BoardNet.SCREEN_5V, {Ref.DISPLAY_FUSE}, SCREEN_AMPS),
                *_shares(
                    board, BoardNet.SCREEN_5V, {Ref.DISPLAY_CONNECTOR}, -SCREEN_AMPS
                ),
            ),
        ),
        HoleLimit(
            "+3V3 from the Pi to the sensors",
            three_volts,
            (
                *_shares(board, three_volts, {header}, SENSOR_AMPS),
                *_shares(board, three_volts, sensing, -SENSOR_AMPS),
            ),
        ),
        HoleLimit(
            "ground from the Pi to the socket",
            BoardNet.GROUND,
            (
                *_shares(board, BoardNet.GROUND, {header}, PATH_AMPS),
                *_shares(board, BoardNet.GROUND, {Ref.POWER_INPUT}, -PATH_AMPS),
            ),
        ),
    )


def _shares(
    board: Board, net: BoardNet, references: set[str], amps: float
) -> tuple[tuple[Endpoint, float], ...]:
    """The current that enters at some parts, divided evenly among their pins.

    The shell of the socket is left out, although it carries some of the ground current. That
    makes the four ground contacts carry too much rather than too little.
    """
    pins = [
        pin
        for pin in board.net_members(net)
        if pin.reference in references and pin.pin != UsbCReceptaclePin.SHELL
    ]
    return tuple((pin, amps / len(pins)) for pin in pins)
