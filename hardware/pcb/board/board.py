"""The chessboard: one circuit composed of the modules beside this file.

Each ``add_*`` function places the parts of one subject and connects their pins.
Repeated parts are kept by square or bank, and the parts of the control strip are found
by their name in the shared contract. Shared playing-area coordinates become PCB
coordinates in ``placement.py``. ``layout.py`` adds the physical board, and the
``wiring`` package declares the routing intent.
``generate.py`` exports the KiCad project and its review files. Constructing a
`Board` only declares these facts; it needs no KiCad and writes nothing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from pcb.board.design_rules import design_rules
from pcb.board.display import add_display
from pcb.board.host import add_host
from pcb.board.layout import OUTLINE, board_layout
from pcb.board.led_chain import add_led_chain
from pcb.board.led_rail import add_led_rail
from pcb.board.nets import BoardNet
from pcb.board.power_entry import add_power_entry
from pcb.board.probe_pads import add_probe_pads
from pcb.board.schematic_sheets import led_sheets, sensor_sheets
from pcb.board.sensing import add_sensing
from pcb.board.wiring import routing_plan
from pcb.harness import Circuit, SchematicSheet
from shared import wiring
from shared.electronics import Tca9554Pin
from shared.electronics.references import ComponentReference

if TYPE_CHECKING:
    from collections.abc import Callable
    from enum import StrEnum

    from pcb.components.capacitors.capacitor_100_nanofarad import Capacitor100Nanofarad
    from pcb.components.connectors.host_gpio_socket_40_pin import HostGpioSocket40Pin
    from pcb.components.gpio_expanders.gpio_expander_8_bit import GpioExpander8Bit
    from pcb.components.hall_sensors.hall_sensor import HallSensor
    from pcb.components.leds.clocked_rgb_led import ClockedRgbLed
    from pcb.components.resistors.resistor_56_ohm import Resistor56Ohm
    from pcb.harness import BoardComponent


# These enter through connectors, whose pins KiCad cannot recognise as a source.
SUPPLIED_FROM_OUTSIDE = (
    BoardNet.GROUND,
    BoardNet.VBUS,  # USB-C socket.
    BoardNet.THREE_VOLTS_THREE,  # Raspberry Pi.
)
# From VBUS through a resistor and a diode, which KiCad does not take for a source either.
SUPPLIED_THROUGH_A_DIODE = (BoardNet.COMPARATOR_SUPPLY,)


class Board(Circuit[BoardNet]):
    """The composed board: real component instances and their one pin map."""

    # Work that must end before an order. The order note repeats it for the shop.
    fabrication_pending: tuple[str, ...] = ()

    # host.py
    host_header: HostGpioSocket40Pin

    # led_chain.py, by square name in chain order
    leds: dict[str, ClockedRgbLed]
    led_bypasses: dict[str, Capacitor100Nanofarad]
    led_turn_terminations: dict[str, Resistor56Ohm]

    # sensing.py, by square name and by bank label
    sensors: dict[str, HallSensor]
    sensor_bypasses: dict[str, Capacitor100Nanofarad]
    sensor_banks: dict[str, GpioExpander8Bit]
    bank_bypasses: dict[str, Capacitor100Nanofarad]

    def __init__(self) -> None:
        super().__init__(BoardNet, outline=OUTLINE)
        self.power_flags = SUPPLIED_FROM_OUTSIDE + SUPPLIED_THROUGH_A_DIODE
        power = self._sheet("USB-C input, input switch and rocker", add_power_entry)
        host = self._sheet("Raspberry Pi and its serial console", add_host)
        screen = self._sheet("Screen and touch", add_display)
        led_rail = self._sheet("LED supply switch and LED data buffer", add_led_rail)
        add_led_chain(self)
        add_sensing(self)
        test_pads = self._sheet("Test pads", add_probe_pads)
        self.sheets = (
            power,
            host,
            screen,
            led_rail,
            *led_sheets(self),
            *sensor_sheets(self),
            test_pads,
        )
        self.design_rules = design_rules(self)
        self.layout = board_layout(self)
        self.validate()

    def _sheet(self, title: str, add: Callable[[Board], None]) -> SchematicSheet:
        """Give the parts that one module places a page, in the order of the module."""
        first = len(self._components)
        add(self)
        return SchematicSheet(title, tuple(self._components)[first:])

    def route(self) -> None:
        """Lay out copper from the components' declared pin maps."""
        # The router needs KiCad, which a declared board does not.
        from pcb.harness.base.pcbnew.routing.run import route

        route(
            self,
            routing_plan(self),
            self.design_rules.routing,
            self.design_rules.areas,
        )

    @property
    def strip_parts(self) -> dict[ComponentReference, BoardComponent[StrEnum]]:
        """The parts of the control strip, by their name in the shared contract."""
        names = {reference.value: reference for reference in ComponentReference}
        return {
            names[part.reference]: cast("BoardComponent[StrEnum]", part)
            for part in self.components()
            if part.reference in names
        }

    def sensor(self, square: str) -> HallSensor:
        """Return the individual Hall sensor placed on this square."""
        try:
            return self.sensors[square]
        except KeyError as error:
            raise ValueError(f"unknown square: {square}") from error

    def sense_input(self, square: str) -> tuple[GpioExpander8Bit, Tca9554Pin]:
        """Return the expander and the input pin that read this square."""
        assignment = wiring.expander_of(wiring.parse_square(square))
        return self.sensor_banks[assignment.bank.label], Tca9554Pin[
            f"P{assignment.pin_index}"
        ]

    @property
    def sensing_components(
        self,
    ) -> tuple[HallSensor | GpioExpander8Bit | Capacitor100Nanofarad, ...]:
        """Actual Hall sensors, input banks and their supply bypass capacitors."""
        return (
            *self.sensors.values(),
            *self.sensor_bypasses.values(),
            *self.sensor_banks.values(),
            *self.bank_bypasses.values(),
        )
