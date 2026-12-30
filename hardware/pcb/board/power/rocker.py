"""The power rocker: a small current through its contact switches the board.

    VBUS --- series --- contact ---+--- top ---+--- pin of the low-supply comparator
                                   |           |
                                  load       bottom, and beside it the share of +5V
                                   |           |
                                  GND         GND, +5V

The share of +5V moves the threshold: the supply has to be higher to start the board than to
keep it running. While +5V is still at 0 V, as with a short on it, a smaller loss of the supply
opens the switch.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

from pcb.harness.base.spice.render.program import SpiceProgram
from shared.electronics.references import ComponentReference as Ref

from .contract import resistance
from .input_switch import (
    BIAS_AMPS,
    OFFSET_VOLTS,
    ON_RESISTANCE_OHMS_MAX,
    REFERENCE_VOLTS,
    SupplyThresholds,
)
from .led_startup import BULK_SERIES_OHMS
from .running_board import PI_STOPS_VOLTS, BulkCapacitor, RunningBoard, Supply
from .spread import Spread, worst_case
from .supply import PATH_AMPS, SOCKET_OHMS
from .switch_model import TYPICAL_TRANSISTOR, SwitchCorner, Transistor
from .usb_input import UsbInput
from .usb_inrush import START_SECONDS_MAX, FiveVoltRail

# What the switch itself takes off +5V, from no load to the current that the path is made for.
SWITCH_LOSS_VOLTS = Spread(
    0.0, PATH_AMPS / 2 * ON_RESISTANCE_OHMS_MAX, PATH_AMPS * ON_RESISTANCE_OHMS_MAX
)
# In this time +5V sinks far below its normal value if the switch has opened.
SETTLING_SECONDS = 20e-3


@dataclass(frozen=True)
class RockerNetwork:
    """The resistors between the USB supply and the comparator, in ohm."""

    series: Spread
    load: Spread
    top: Spread
    bottom: Spread
    output_share: Spread

    @classmethod
    def approved(cls) -> RockerNetwork:
        """The network that the shared contract places."""
        return cls(
            series=resistance(Ref.ROCKER_SERIES),
            load=resistance(Ref.ROCKER_LOAD),
            top=resistance(Ref.LOW_SUPPLY_TOP),
            bottom=resistance(Ref.LOW_SUPPLY_BOTTOM),
            output_share=resistance(Ref.LOW_SUPPLY_OUTPUT_SHARE),
        )

    @property
    def parts(self) -> tuple[Spread, ...]:
        return self.series, self.load, self.top, self.bottom, self.output_share


def rocker_thresholds(
    network: RockerNetwork,
    reference: Spread = REFERENCE_VOLTS,
    offset: Spread = OFFSET_VOLTS,
    bias: Spread = BIAS_AMPS,
) -> SupplyThresholds:
    """The USB voltages at which a closed rocker turns the board on and off."""

    def supply_volts(
        pin: float, bias: float, five_volts_follow: bool, *parts: float
    ) -> float:
        """The supply that puts the pin on its threshold, with +5V at 0 V or behind it."""
        loss, series, load, top, bottom, share = parts
        # Ohms between the supply and the pin, and the current that flows there without +5V.
        through = top * (1 + series / load) + series
        amps = pin / bottom + pin / share - bias
        supply = pin * (1 + series / load) + amps * through
        if not five_volts_follow:
            return supply
        return (supply + loss * through / share) / (1 + through / share)

    def rising(reference: float, offset: float, bias: float, *parts: float) -> float:
        return supply_volts(reference + offset, bias, False, *parts)

    def falling(reference: float, offset: float, bias: float, *parts: float) -> float:
        return supply_volts(reference + offset, bias, True, *parts)

    limits = (reference, offset, bias, SWITCH_LOSS_VOLTS, *network.parts)
    return SupplyThresholds(worst_case(rising, *limits), worst_case(falling, *limits))


def _contact_volts(supply_volts: float, *parts: float) -> float:
    """The steady voltage behind a closed rocker, without +5V."""
    series, load, top, bottom, _ = parts
    behind_contact = load * (top + bottom) / (load + top + bottom)
    return supply_volts * behind_contact / (behind_contact + series)


def series_watts(network: RockerNetwork, supply_volts: float) -> Spread:
    """The heat in the series resistor while the rocker is closed."""

    def watts(*parts: float) -> float:
        series = parts[0]
        return (supply_volts - _contact_volts(supply_volts, *parts)) ** 2 / series

    return worst_case(watts, *network.parts)


def load_watts(network: RockerNetwork, supply_volts: float) -> Spread:
    """The heat in the load resistor while the rocker is closed."""

    def watts(*parts: float) -> float:
        load = parts[1]
        return _contact_volts(supply_volts, *parts) ** 2 / load

    return worst_case(watts, *network.parts)


def contact_program(
    moves: tuple[float, ...],
    supply_volts: float,
    values: Mapping[Ref, float] | None = None,
    transistor: Transistor = TYPICAL_TRANSISTOR,
) -> SpiceProgram:
    """Simulate the typical board while the open contact changes state at each of ``moves``.

    ``values`` stands for other parts. Results: ``on`` is the time at which +5V first passes
    2 V, ``restarts`` the time from there to the last such moment, which is zero if the board
    started only once, ``lowest`` is the least +5V in the moment after the last move, ``left``
    is +5V at the end, and ``left_amps`` the current through the input switch then. If the last
    move opens the contact, ``off`` is the time at which +5V sinks to where a Pi stops.
    """
    rail = FiveVoltRail.approved()
    contact = "0 0" + "".join(
        f" {at} {index % 2} {at + 1e-7} {(index + 1) % 2}"
        for index, at in enumerate(moves)
    )
    board = RunningBoard(
        supply=Supply(f"PWL(0 0 1u {supply_volts})", SOCKET_OHMS),
        usb=UsbInput.approved().hardest_ringing(),
        switch=replace(
            SwitchCorner.typical().with_values(values or {}), transistor=transistor
        ),
        five_volt_bulk=BulkCapacitor(rail.bulk_farads.typical, BULK_SERIES_OHMS),
        five_volt_ceramic_farads=rail.ceramic_farads.typical,
        header_amps=0.5,
        contact=f"PWL({contact})",
    )
    end = max(moves) + START_SECONDS_MAX
    return SpiceProgram(
        "Rocker contact and input switch",
        rows=[*board.rows(), f".tran 50u {end} 0 50u uic"],
        controls=[
            "meas tran first_on when v(five)=2 rise=1",
            "meas tran last_on when v(five)=2 rise=last",
            "let result_on = first_on",
            "let result_restarts = last_on - first_on",
            (
                f"meas tran result_lowest min v(five) from={moves[-1]}"
                f" to={moves[-1] + SETTLING_SECONDS}"
            ),
            *(
                [f"meas tran result_off when v(five)={PI_STOPS_VOLTS + 0.1} fall=1"]
                if len(moves) % 2 == 0
                else []
            ),
            f"meas tran result_left find v(five) at={0.999 * end}",
            f"meas tran result_left_amps find i(vload) at={0.999 * end}",
        ],
    )
