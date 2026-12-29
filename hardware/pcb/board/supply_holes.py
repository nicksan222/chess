"""No via and no plated pin of a supply gets hot, whatever its neighbours leave it to carry.

`copper_checks.py` runs these limits with its own, which judge the voltage that a supply
loses. That voltage hardly changes when some of several vias are missing, but the ones that
are left then carry far more.

A hole may get 25 K warmer than the board. No sheet says so: it is a choice between the 22 K
of the warmest via of this board and the 68 K of the same via without the two beside it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pcbnew

from pcb.components.connectors.usb_c_receptacle_16_pin import UsbCReceptaclePin
from pcb.harness import Endpoint
from pcb.harness.checks.pcbnew.hole_currents import hole_currents
from shared.electronics.references import ComponentReference as Ref

from .nets import BoardNet
from .power.contract import resistance
from .power.efuse import current_limit_amps
from .power.led_supply import led_limit_amps
from .power.supply import DISPLAY_AMPS, SENSOR_AMPS
from .stackup import COPPER_MM

if TYPE_CHECKING:
    from .board import Board

MOST_RISE_KELVIN = 25.0
# Half of this makes the warmest via 1 K cooler.
CELL_MM = 1.0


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
    header, screen = board.host_header.reference, Ref.DISPLAY_CONNECTOR
    leds = {led.reference for led in board.leds.values()}
    three_volts = BoardNet.THREE_VOLTS_THREE
    sensing = {pin.reference for pin in board.net_members(three_volts)}
    sensing -= {header, screen}
    input_amps = current_limit_amps(resistance(Ref.EFUSE_CURRENT_LIMIT)).maximum
    led_amps = led_limit_amps(resistance(Ref.LED_SWITCH_LIMIT)).maximum
    return (
        HoleLimit(
            "VBUS from the socket to the eFuse",
            BoardNet.VBUS,
            (
                *_shares(board, BoardNet.VBUS, {Ref.POWER_INPUT}, input_amps),
                *_shares(board, BoardNet.VBUS, {Ref.INPUT_EFUSE}, -input_amps),
            ),
        ),
        HoleLimit(
            "+5V from the eFuse to the Pi",
            BoardNet.FIVE_VOLTS,
            (
                *_shares(board, BoardNet.FIVE_VOLTS, {Ref.INPUT_EFUSE}, input_amps),
                *_shares(board, BoardNet.FIVE_VOLTS, {header}, -input_amps),
            ),
        ),
        HoleLimit(
            "+5V from the eFuse to the LED switch",
            BoardNet.FIVE_VOLTS,
            (
                *_shares(board, BoardNet.FIVE_VOLTS, {Ref.INPUT_EFUSE}, led_amps),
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
            "+3V3 from the Pi to the screen and the sensors",
            three_volts,
            (
                *_shares(board, three_volts, {header}, DISPLAY_AMPS + SENSOR_AMPS),
                *_shares(board, three_volts, {screen}, -DISPLAY_AMPS),
                *_shares(board, three_volts, sensing, -SENSOR_AMPS),
            ),
        ),
        HoleLimit(
            "ground from the Pi to the socket",
            BoardNet.GROUND,
            (
                *_shares(board, BoardNet.GROUND, {header}, input_amps),
                *_shares(board, BoardNet.GROUND, {Ref.POWER_INPUT}, -input_amps),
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
