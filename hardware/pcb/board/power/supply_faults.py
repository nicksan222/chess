"""Simulations of what the eFuse has to tell apart while the board runs.

It has to open for a supply that runs away and for a short, and to stay closed when the load
vanishes. Each function takes the corner of the parts that is worst for its case. The model
is `running_board.py`, which says what it leaves out.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

from pcb.harness.base.spice.render.program import SpiceProgram, run_program
from shared.components.power_supply import POWER_SUPPLY_OUTPUT_VOLTS
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX

from .ceramic_bias import RAIL_10U
from .contract import capacitance, resistance
from .led_startup import BULK_SERIES_OHMS
from .led_supply import led_frame_amps, led_limit_amps
from .running_board import BulkCapacitor, LedSupply, RunningBoard
from .supply import (
    DISPLAY_AMPS,
    HIGHEST_AT_PLUG,
    INPUT_COPPER_OHMS,
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    PI_3B_PEAK_AMPS,
    PI_WARNING_TOLERANCE,
    PI_WARNING_VOLTS,
    SENSOR_AMPS,
    SOCKET_OHMS,
    SupplyCase,
)
from .usb_input import InputCorner, UsbInput
from .usb_inrush import CABLE_HENRY, FiveVoltRail

# Rubycon ZLH, 16 V 470 uF, 8 x 11.5 mm: the same capacitor at 20 C, at -10 C, and at the end
# of its 8000 hours at 105 C. It may then have lost a quarter of its capacitance and have twice
# the dissipation factor; assumed is that its series resistance doubles as well.
_BULK_FARADS = capacitance(Ref.FIVE_VOLT_BULK).minimum
NEW_BULK = BulkCapacitor(_BULK_FARADS, BULK_SERIES_OHMS)
COLD_BULK = BulkCapacitor(_BULK_FARADS, 0.19)
WORN_BULK = BulkCapacitor(0.75 * _BULK_FARADS, 2 * BULK_SERIES_OHMS)
WORN_AND_COLD_BULK = BulkCapacitor(WORN_BULK.farads, 2 * COLD_BULK.ohms)

LED_LIMIT_AMPS = led_limit_amps(resistance(Ref.LED_SWITCH_LIMIT)).maximum
# At this voltage even the detector that reports last has reported a low supply.
PI_FLOOR_VOLTS = PI_WARNING_VOLTS * (1 - PI_WARNING_TOLERANCE)
# Assumed: for so long a Pi rides through a dip on the input capacitors of its own regulators.
# No document of Raspberry Pi says for how long. The first board has to show it.
PI_RIDE_THROUGH_SECONDS = 100e-6
# Raspberry Pi 4 Model B data sheet, release 1.1, table 2 (page 7). The Compute Modules 3+ and
# 4 have the same limit, so it is assumed for every Pi.
PI_VOLTS_ABSOLUTE_MAX = 6.0
# The chips on +5V and on LED_5V: TPS2553 (SLVS841G 6.1) and AHCT125 (SCLS264R 5.1).
CHIP_VOLTS_ABSOLUTE_MAX = 7.0

# Any normal supply can run away. +5V gets highest if the cable takes nothing off. The eFuse has
# opened long before the end.
RUNAWAY_STARTS = tuple(
    SupplyCase(case.volts) for case in (LOWEST_BEHIND_CABLE, NOMINAL, HIGHEST_AT_PLUG)
)
RUNAWAY_END_VOLTS = 9.0
# In volts per second. The last one is the fastest change that USB Power Delivery allows a
# supply (TI TPS65988, SLVSDB5B 6.7, "maximum slew rate for positive voltage transitions").
USB_CLIMBS = (100.0, 1e3, 3e3, 10e3, 15e3, 20e3, 25e3, 30e3)
# On to a step. +5V gets highest at the fastest climb that does not yet make the eFuse open as
# for a short. Where that is depends on C1 and on the start, so each climb is 5 % above the last.
FASTER_CLIMBS = (*(30e3 * 1.05**step for step in range(1, 50)), 1e6, 3e6)
SHORTED_WIRE_OHMS = 0.005
# A wire, and two shorts that resist a little: their spike at the eFuse is higher. Above about
# 0.6 ohm the eFuse waits for its timer, which the model does not know.
SHORTS_OHMS = (SHORTED_WIRE_OHMS, 0.1, 0.3)
FAULT_SECONDS = 50e-6


def _source_ohms(case: SupplyCase) -> float:
    return case.cable_ohms + SOCKET_OHMS + INPUT_COPPER_OHMS


def _ceramic_farads(rail: FiveVoltRail) -> float:
    left = RAIL_10U.share_left(POWER_SUPPLY_OUTPUT_VOLTS)
    return rail.ceramic_farads.minimum * left


@dataclass(frozen=True)
class Climb:
    """A supply whose voltage climbs evenly from a normal one."""

    start: SupplyCase
    volts_per_second: float


def runaway_program(
    usb: UsbInput,
    bulk: BulkCapacitor,
    climb: Climb,
    *,
    leds_on: bool,
    cable_henry: float = CABLE_HENRY,
) -> SpiceProgram:
    """The voltage of the supply climbs evenly. No Pi loads the board: it would lower the peak.

    Result: ``volts``, the peak of +5V, or that of LED_5V if the LEDs are on. They are dark.
    """
    rail = FiveVoltRail.approved()
    board = RunningBoard(
        usb=usb.latest_trip(),
        supply_ohms=_source_ohms(climb.start),
        efuse_limit_amps=rail.limit_amps.maximum,
        five_volt_bulk=bulk,
        five_volt_ceramic_farads=_ceramic_farads(rail),
        header_amps=0.0,
        leds=LedSupply(LED_LIMIT_AMPS, bulk, led_frame_amps(0)) if leds_on else None,
        cable_henry=cable_henry,
    )
    volts = climb.start.volts
    top_at = FAULT_SECONDS + (RUNAWAY_END_VOLTS - volts) / climb.volts_per_second
    corners = (0, volts, FAULT_SECONDS, volts, top_at, RUNAWAY_END_VOLTS)
    end = top_at + 2 * FAULT_SECONDS
    return SpiceProgram(
        "Supply voltage that runs away",
        rows=[
            *board.rows(f"PWL({' '.join(map(str, corners))})"),
            f".tran {end / 2000} {end}",
        ],
        controls=[f"meas tran result_volts max v({'led' if leds_on else 'five'})"],
    )


@cache
def highest_runaway_volts(
    usb: UsbInput,
    bulk: BulkCapacitor,
    climbs: tuple[float, ...],
    *,
    leds_on: bool = False,
    cable_henry: float = CABLE_HENRY,
) -> float:
    """The same peak at the worst of the climbs, from the worst normal voltage."""
    programs = (
        runaway_program(
            usb, bulk, Climb(start, climb), leds_on=leds_on, cable_henry=cable_henry
        ).expect("volts", start.volts, RUNAWAY_END_VOLTS)
        for start in RUNAWAY_STARTS
        for climb in climbs
    )
    return max(run_program(program)["result_volts"] for program in programs)


def led_short_program(
    usb: UsbInput,
    bulk: BulkCapacitor,
    case: SupplyCase,
    pi_amps: float,
    cable_henry: float = CABLE_HENRY,
) -> SpiceProgram:
    """A short behind the LED switch while the brightest frame shows.

    The eFuse cuts the first rush, and the cable then lifts its input for some microseconds.
    The quickest over-voltage pin is the first to take that for a supply that is too high.

    Results: ``below``, the seconds that +5V spends under the voltage at which a Pi has surely
    reported a low supply, and ``after``, +5V in volts at the end.
    """
    rail = FiveVoltRail.approved()
    board = RunningBoard(
        usb=usb.quickest_trip(),
        supply_ohms=_source_ohms(case),
        efuse_limit_amps=rail.limit_amps.minimum,
        five_volt_bulk=bulk,
        five_volt_ceramic_farads=_ceramic_farads(rail),
        header_amps=pi_amps + DISPLAY_AMPS + SENSOR_AMPS,
        leds=LedSupply(LED_LIMIT_AMPS, NEW_BULK, LED_FRAME_AMPS_MAX),
        cable_henry=cable_henry,
    )
    return SpiceProgram(
        "Short on the LED supply",
        rows=[*board.rows(f"DC {case.volts}"), *_short("led"), ".tran 50n 0.5m 0 50n"],
        controls=[
            f"let low = v(five) lt {PI_FLOOR_VOLTS}",
            "meas tran result_below integ low",
            "meas tran result_after find v(five) at=0.49m",
        ],
    )


def five_volt_short_program(
    usb: InputCorner,
    efuse_limit_amps: float,
    case: SupplyCase,
    cable_henry: float = CABLE_HENRY,
    short_ohms: float = SHORTED_WIRE_OHMS,
) -> SpiceProgram:
    """A short on +5V on a board that draws nothing else.

    Results: ``vbus``, the peak at the eFuse input in volts, ``peak_amps`` out of the supply,
    and ``held_amps``, the same once the eFuse holds the short. It is zero if the eFuse took
    the spike of the cable for a supply that is too high, and stays off.
    """
    board = RunningBoard(
        usb=usb,
        supply_ohms=_source_ohms(case),
        efuse_limit_amps=efuse_limit_amps,
        five_volt_bulk=NEW_BULK,
        five_volt_ceramic_farads=_ceramic_farads(FiveVoltRail.approved()),
        header_amps=0.0,
        leds=None,
        cable_henry=cable_henry,
    )
    return SpiceProgram(
        "Short on the +5V supply",
        rows=[
            *board.rows(f"DC {case.volts}"),
            *_short("five", short_ohms),
            ".tran 20n 0.5m 0 20n",
        ],
        controls=[
            "meas tran result_vbus max v(vbus)",
            "let from_supply = -i(vsupply)",
            "meas tran result_peak_amps max from_supply",
            "meas tran result_held_amps avg from_supply from=0.3m to=0.5m",
        ],
    )


def vanishing_load_program(
    usb: UsbInput, bulk: BulkCapacitor, case: SupplyCase, cable_henry: float
) -> SpiceProgram:
    """A 3B at its peak, the screen, the sensors and the brightest frame stop at once.

    The current in the cable then lifts the input of the eFuse. All of the load hangs on +5V,
    because the capacitor of LED_5V would only help. Result: ``overvoltage_pin``, the peak at
    this pin in volts.
    """
    rail = FiveVoltRail.approved()
    board = RunningBoard(
        usb=usb.quickest_trip(),
        supply_ohms=_source_ohms(case),
        efuse_limit_amps=rail.limit_amps.minimum,
        five_volt_bulk=bulk,
        five_volt_ceramic_farads=_ceramic_farads(rail),
        header_amps=0.0,
        leds=None,
        cable_henry=cable_henry,
    )
    amps = PI_3B_PEAK_AMPS + DISPLAY_AMPS + SENSOR_AMPS + LED_FRAME_AMPS_MAX
    gone = FAULT_SECONDS + 1e-7
    return SpiceProgram(
        "Load that vanishes",
        rows=[
            *board.rows(f"DC {case.volts}"),
            f"Iload five 0 PWL(0 {amps} {FAULT_SECONDS} {amps} {gone} 0)",
            ".tran 50n 0.3m 0 50n",
        ],
        controls=["meas tran result_overvoltage_pin max v(ovlo)"],
    )


def _short(node: str, ohms: float = SHORTED_WIRE_OHMS) -> list[str]:
    """A short from ``node`` to ground that begins ``FAULT_SECONDS`` after the start."""
    return [
        f"Vfault fault 0 PWL(0 0 {FAULT_SECONDS} 0 {FAULT_SECONDS + 1e-7} 1)",
        f"Sfault {node} 0 fault 0 shorted OFF",
        f".model shorted sw(vt=0.5 vh=0 ron={ohms} roff=1g)",
    ]
