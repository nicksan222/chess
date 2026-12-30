"""Simulations of plugging the USB cable in, and of the input switch starting +5V.

The model does not know:

- The real cable. Its inductance is an assumption, and it has no loss at high frequency,
  so the real ringing dies down sooner.
- The series resistance of the ceramics, and how their loss under voltage varies between
  parts. The curves of the maker are typical ones.
- What a Pi draws in its first milliseconds. Raspberry Pi publishes neither that nor the
  capacitors at its input, so both are assumptions.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from pcb.harness.base.spice.render.program import SpiceProgram
from shared.electronics.references import ComponentReference as Ref

from .contract import capacitance
from .led_startup import BULK_SERIES_OHMS
from .running_board import CABLE_HENRY, BulkCapacitor, RunningBoard, Supply
from .spread import Spread, total
from .supply import CABLE_15W_OHMS, INPUT_COPPER_OHMS, SOCKET_OHMS, SupplyCase
from .switch_model import SwitchCorner
from .usb_input import InputCorner

# The highest fixed voltage that a USB-C supply can put on the plug by mistake.
WRONG_SUPPLY_VOLTS = 20.0
# Assumed: the input capacitors of a Pi and what hangs on it, and the current it starts with.
PI_FARADS = 400e-6
PI_START_AMPS = 1.0
# From the plug, or from the rocker, until the switch closes.
START_SECONDS_MAX = 1.2
# In this time the supply of a simulated plug comes up. ngspice cannot follow a sudden one
# through its current limit; `plug_program` has the sudden plug.
PLUG_SECONDS = 100e-6


@dataclass(frozen=True)
class FiveVoltRail:
    """The capacitors on +5V."""

    bulk_farads: Spread
    ceramic_farads: Spread

    @classmethod
    def approved(cls) -> FiveVoltRail:
        """The parts that the shared contract places."""
        return cls(
            bulk_farads=capacitance(Ref.FIVE_VOLT_BULK),
            ceramic_farads=total(
                capacitance(Ref.FIVE_VOLT_CERAMIC_1),
                capacitance(Ref.FIVE_VOLT_CERAMIC_2),
                capacitance(Ref.FIVE_VOLT_CERAMIC_3),
                capacitance(Ref.LED_SWITCH_INPUT),
            ),
        )


def source_ohms(case: SupplyCase) -> float:
    """From the supply to the input switch."""
    return case.cable_ohms + SOCKET_OHMS + INPUT_COPPER_OHMS


def plug_program(
    usb: InputCorner,
    switch: SwitchCorner,
    supply_volts: float,
    cable_henry: float = CABLE_HENRY,
) -> SpiceProgram:
    """Touch a live cable to the socket: the hardest case, a USB-A to C cable or adapter.

    A USB-C supply waits for the board's 5.1 kohm resistors and raises VBUS slowly.
    """
    supply = Supply(
        f"PWL(0 0 1u 0 1.01u {supply_volts})",
        CABLE_15W_OHMS + SOCKET_OHMS,
        henry=cable_henry,
    )
    return _plug_peaks(
        [*_empty_board(usb, switch, supply).rows(), ".tran 20n 1m 0 50n uic"]
    )


def bouncing_plug_program(
    usb: InputCorner,
    switch: SwitchCorner,
    supply_volts: float,
    gone_seconds: float,
    cable_henry: float = CABLE_HENRY,
) -> SpiceProgram:
    """The same supply loses contact for ``gone_seconds`` after it has been there for long."""
    supply = Supply(
        f"DC {supply_volts}", CABLE_15W_OHMS + SOCKET_OHMS, henry=cable_henry, plug=True
    )
    back = 1e-6 + gone_seconds
    moves = f"PWL(0 1 1u 1 1.01u 0 {back} 0 {back + 1e-8} 1)"
    end = back + 0.3e-3
    return _plug_peaks(
        [
            *_empty_board(usb, switch, supply).rows(),
            f"Vplug plugged 0 {moves}",
            f".tran {end / 5000} {end} 0 {max(50e-9, end / 40000)}",
        ]
    )


def shorted_supply_program(
    usb: InputCorner,
    switch: SwitchCorner,
    supply_volts: float,
    cable_henry: float = CABLE_HENRY,
) -> SpiceProgram:
    """A supply becomes a short after it has been there for long, with the rocker open.

    The capacitor behind the rocker is charged to the supply then. It pulls ROCKER_ON and,
    through the divider, a pin of the comparators below ground. Results: ``rocker_on`` and
    ``low_sense``, the lowest of both in volts. The pin is taken for one that lets nothing out.
    """
    supply = Supply(
        f"PWL(0 {supply_volts} 10u {supply_volts} 10.1u 0)",
        CABLE_15W_OHMS + SOCKET_OHMS,
        henry=cable_henry,
    )
    board = replace(_empty_board(usb, switch, supply), contact="DC 0")
    return SpiceProgram(
        "Supply that becomes a short",
        rows=[*board.rows(), ".tran 50n 1m 0 100n"],
        controls=[
            "meas tran result_rocker_on min v(rocker_on)",
            "meas tran result_low_sense min v(low_sense)",
        ],
    )


def _empty_board(
    usb: InputCorner, switch: SwitchCorner, supply: Supply
) -> RunningBoard:
    """Without a Pi and without the ceramics, which would only hold +5V down."""
    return RunningBoard(
        supply=supply,
        usb=usb,
        switch=switch,
        five_volt_bulk=BulkCapacitor(
            capacitance(Ref.FIVE_VOLT_BULK).minimum, BULK_SERIES_OHMS
        ),
        five_volt_ceramic_farads=1e-9,
    )


def _plug_peaks(rows: list[str]) -> SpiceProgram:
    """The peaks ``vbus``, ``five`` and ``gate`` and the lowest ``low_sense``, all in volts.

    ``gate`` is between gate and source.
    """
    return SpiceProgram(
        "Hot plug of the USB cable",
        rows=rows,
        controls=[
            "meas tran result_vbus max v(vbus)",
            "meas tran result_five max v(five)",
            "let gate_source = abs(v(vbus)-v(gate))",
            "meas tran result_gate max gate_source",
            "meas tran result_low_sense min v(low_sense)",
        ],
    )


def start_program(
    rail: FiveVoltRail,
    switch: SwitchCorner,
    case: SupplyCase,
    limit_amps: float,
    *,
    with_pi: bool = True,
) -> SpiceProgram:
    """Plug in a supply with a closed rocker and a Pi that starts as soon as it can.

    Results: ``amps``, the peak from the supply, ``lowest``, VBUS while +5V rises, ``rise``,
    the time that +5V takes from 0.5 to 4.5 V, ``five``, +5V at the end, ``seconds``, the time
    until +5V reaches 90 % of the supply, and ``restarts``, the time between the first and the
    last such moment.
    """
    pi_farads, pi_amps = (PI_FARADS, PI_START_AMPS) if with_pi else (0.0, 0.0)
    bulk = BulkCapacitor(rail.bulk_farads.maximum + pi_farads, BULK_SERIES_OHMS)
    board = RunningBoard(
        supply=Supply(
            f"PWL(0 0 {PLUG_SECONDS} {case.volts})", source_ohms(case), limit_amps
        ),
        usb=InputCorner(capacitance(Ref.INPUT_CAPACITOR).typical, 1.0),
        switch=switch,
        five_volt_bulk=bulk,
        five_volt_ceramic_farads=rail.ceramic_farads.maximum,
        header_amps=pi_amps,
    )
    end = START_SECONDS_MAX
    return SpiceProgram(
        "Input switch starting the +5V supply",
        rows=[*board.rows(), f".tran {end / 5000} {end} 0 20u uic"],
        controls=[
            # Only after the plug, whose own rush lasts some microseconds.
            "meas tran result_amps max i(lsupply) from=0.05",
            "meas tran result_lowest min v(vbus) from=0.05",
            "meas tran begun when v(five)=0.5 rise=1",
            "meas tran risen when v(five)=4.5 rise=1",
            "let result_rise = risen - begun",
            f"meas tran result_five find v(five) at={0.99 * end}",
            f"meas tran result_seconds when v(five)={0.9 * case.volts} rise=1",
            f"meas tran last_up when v(five)={0.9 * case.volts} rise=last",
            "let result_restarts = last_up - result_seconds",
        ],
    )
