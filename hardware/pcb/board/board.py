"""The chessboard: one circuit composed of the modules beside this file.

Each ``add_*`` function places the parts of one subject and connects their pins.
Parts that routing, tests or CAD need to find again are kept as attributes. Shared
playing-area coordinates become PCB coordinates in ``placement.py``. ``layout.py``
adds the physical board, and the ``wiring`` package declares the routing intent.
``generate.py`` exports the KiCad project and its review files. Constructing a
`Board` only declares these facts; it needs no KiCad and writes nothing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.controls import add_controls
from pcb.board.display import add_display
from pcb.board.host import add_host
from pcb.board.layout import DESIGN_RULES, OUTLINE, board_layout
from pcb.board.led_chain import add_led_chain
from pcb.board.led_rail import add_led_rail
from pcb.board.nets import BoardNet
from pcb.board.power_entry import add_power_entry
from pcb.board.sensing import add_sensing
from pcb.board.wiring import routing_plan, signal_routes
from pcb.harness import Circuit
from shared import wiring
from shared.electronics import Tca9554Pin

if TYPE_CHECKING:
    from pcb.components.capacitors.capacitor_1_microfarad import Capacitor1Microfarad
    from pcb.components.capacitors.capacitor_1_nanofarad import Capacitor1Nanofarad
    from pcb.components.capacitors.capacitor_10_nanofarad import Capacitor10Nanofarad
    from pcb.components.capacitors.capacitor_100_nanofarad import Capacitor100Nanofarad
    from pcb.components.capacitors.polarized_capacitor_560_microfarad import (
        PolarizedCapacitor560Microfarad,
    )
    from pcb.components.connectors.host_gpio_socket_40_pin import HostGpioSocket40Pin
    from pcb.components.connectors.power_connector_4_pin import PowerConnector4Pin
    from pcb.components.gpio_expanders.gpio_expander_8_bit import GpioExpander8Bit
    from pcb.components.hall_sensors.hall_sensor import HallSensor
    from pcb.components.leds.clocked_rgb_led import ClockedRgbLed
    from pcb.components.level_shifters.logic_level_shifter_4_channel import (
        LogicLevelShifter4Channel,
    )
    from pcb.components.mosfets.led_power_mosfet import LedPowerMosfet
    from pcb.components.power.electronic_fuse import ElectronicFuse
    from pcb.components.power.fuse_2_ampere import Fuse2Ampere
    from pcb.components.resistors.precision_resistor_169_kilohm import (
        PrecisionResistor169Kilohm,
    )
    from pcb.components.resistors.precision_resistor_604_kilohm import (
        PrecisionResistor604Kilohm,
    )
    from pcb.components.resistors.resistor_1_65_kilohm import Resistor1Point65Kilohm
    from pcb.components.resistors.resistor_1_kilohm import Resistor1Kilohm
    from pcb.components.resistors.resistor_56_ohm import Resistor56Ohm
    from pcb.components.resistors.resistor_261_kilohm import Resistor261Kilohm
    from pcb.components.switches.tactile_button import TactileButton
    from pcb.components.tvs_diodes.bidirectional_tvs_12_volt import (
        BidirectionalTvs12Volt,
    )
    from pcb.harness import NetRoute


class Board(Circuit[BoardNet]):
    """The composed board: real component instances and their one pin map."""

    design_rules = DESIGN_RULES
    fabrication_pending = (
        "Declare symbol electrical pin roles for meaningful electrical ERC.",
        "Reassess manufacturing constraints and stackup for physical release.",
        "Extend electrical simulations beyond the modeled sensing and button paths.",
        "Review the engineering assumptions in docs/pcb-assumptions.md.",
    )

    # power_entry.py
    power_connector: PowerConnector4Pin
    input_fuse: Fuse2Ampere
    input_tvs: BidirectionalTvs12Volt
    input_bypass: Capacitor1Microfarad
    electronic_fuse: ElectronicFuse
    current_limit_resistor: Resistor1Point65Kilohm
    slew_capacitor: Capacitor10Nanofarad
    timer_capacitor: Capacitor1Nanofarad
    overvoltage_top: PrecisionResistor604Kilohm
    overvoltage_bottom: PrecisionResistor169Kilohm
    overvoltage_filter: Capacitor10Nanofarad
    enable_top: PrecisionResistor604Kilohm
    enable_bottom: Resistor261Kilohm
    switch_wetting_load: Resistor1Kilohm
    input_bulk_capacitor: PolarizedCapacitor560Microfarad
    host_bulk_capacitor: PolarizedCapacitor560Microfarad

    # host.py
    host_header: HostGpioSocket40Pin

    # controls.py, by button name
    buttons: dict[str, TactileButton]

    # led_rail.py
    led_power_switch: LedPowerMosfet
    led_buffer: LogicLevelShifter4Channel
    led_data_termination: Resistor56Ohm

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
        add_power_entry(self)
        add_host(self)
        add_display(self)
        add_controls(self)
        add_led_rail(self)
        add_led_chain(self)
        add_sensing(self)
        self.layout = board_layout(self)
        self.validate()
        self.wiring: tuple[NetRoute, ...] = signal_routes(self)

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
