"""Simulations of what the input switch has to tell apart while the board runs.

It has to open for a supply that runs away and for a short, and to stay closed when the load
vanishes. Each function takes the corner of the parts that is worst for its case. The model
is `running_board.py`, which says what it leaves out.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from functools import cache

from pcb.harness.base.spice.render.program import SpiceProgram, run_program
from shared.components.power_supply import POWER_SUPPLY_OUTPUT_VOLTS
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX

from .ceramic_bias import RAIL_10U
from .contract import capacitance, resistance
from .led_startup import BULK_SERIES_OHMS
from .led_supply import led_frame_amps, led_limit_amps
from .running_board import (
    CABLE_HENRY,
    CABLES_HENRY,
    SUPPLY_CAPACITOR,
    BulkCapacitor,
    LedSupply,
    RunningBoard,
    Supply,
)
from .supply import (
    DISPLAY_AMPS,
    HIGHEST_AT_PLUG,
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    NOMINAL_27W,
    PI_WARNING_TOLERANCE,
    PI_WARNING_VOLTS,
    SENSOR_AMPS,
    SupplyCase,
    amps_with_pi,
)
from .switch_model import SwitchCorner
from .usb_input import UsbInput
from .usb_inrush import (
    PLUG_SECONDS,
    WRONG_SUPPLY_VOLTS,
    FiveVoltRail,
    source_ohms,
)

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
# The approved chips on +5V and on LED_5V: TPS2553 (SLVS841G 6.1) and AHCT125 (SCLS264R 5.1). The
# substitute of the TPS2553 stands less, as much as a Pi (AP22653, DS41186 Rev. 5-2, page 4).
CHIP_VOLTS_ABSOLUTE_MAX = 7.0

# Up to these voltages, ripple included, the whole load may vanish at once from the longest cable
# of an approved supply, and the input switch stays closed: with a 3B or a 4B at its peak, and
# with a 5. Above them the over-voltage comparator may trip. Simulated, and rounded down.
RIDES_THROUGH_VOLTS, PI_5_RIDES_THROUGH_VOLTS = 5.3, 5.2

# Any normal supply can run away. +5V gets highest if the cable takes nothing off.
RUNAWAY_STARTS = tuple(
    SupplyCase(case.volts) for case in (LOWEST_BEHIND_CABLE, NOMINAL, HIGHEST_AT_PLUG)
)
# In volts per second. The last one is the fastest change that USB Power Delivery allows a
# supply (TI TPS65988, SLVSDB5B 6.7, "maximum slew rate for positive voltage transitions").
USB_CLIMBS = (100.0, 1e3, 3e3, 10e3, 15e3, 20e3, 25e3, 30e3)
# The switch has opened long before such a climb ends here.
CLIMB_END_VOLTS = 9.0
# Far faster than that: 15 V in 5 us, up to the highest voltage of a wrong supply.
JUMP_VOLTS_PER_SECOND = 3e6
SHORTED_WIRE_OHMS = 0.005
# A wire, and two shorts that resist a little.
SHORTS_OHMS = (SHORTED_WIRE_OHMS, 0.1, 0.3)
FAULT_SECONDS = 50e-6
# A lasting short is simulated with a wait that is so many times shorter, or the simulation
# would take minutes. Nothing but the pause between two tries depends on it.
SHORTER_WAIT = 10
# With the whole wait, when the short begins and when enough tries are over.
LASTING_SHORT_AT, LASTING_SHORT_END = 1.3, 2.4
# The input switch is closed. ngspice then finds the steady voltages that belong to that, those of
# the comparators' own supply as well. Without this row it may begin with an input switch that is
# only about to close, or with an LED switch that limits the current already: where it does not
# find the steady voltages, it takes those of the first microseconds after a plug.
_RUNNING = ".ic v(gate)=0"


@dataclass(frozen=True)
class CurrentLimit:
    """A supply that holds a current when it is asked for too much."""

    case: SupplyCase
    amps: float
    # At its output. In a short it gives far more than ``amps`` for a moment.
    capacitor: BulkCapacitor = SUPPLY_CAPACITOR


# The briefs of the approved supplies state no limit, so 1.1 to 1.3 times the rating is taken.
# Each one has its own cable. The strongest ones count at the highest voltage of a normal supply,
# too, and there without the loss in the cable, which would only spare the input switch.
WEAK_15W, STRONG_15W = CurrentLimit(NOMINAL, 3.3), CurrentLimit(NOMINAL, 4.0)
RATED_27W, STRONG_27W = CurrentLimit(NOMINAL_27W, 5.0), CurrentLimit(NOMINAL_27W, 6.5)
HIGHEST_15W, HIGHEST_27W = (
    replace(supply, case=HIGHEST_AT_PLUG) for supply in (STRONG_15W, STRONG_27W)
)
BENCH_SUPPLY = CurrentLimit(SupplyCase(5.0, 0.040), 5.0)


def _ceramic_farads(rail: FiveVoltRail) -> float:
    left = RAIL_10U.share_left(POWER_SUPPLY_OUTPUT_VOLTS)
    return rail.ceramic_farads.minimum * left


@dataclass(frozen=True)
class Climb:
    """A supply whose voltage climbs evenly from a normal one."""

    start: SupplyCase
    volts_per_second: float
    end_volts: float = CLIMB_END_VOLTS


def runaway_program(
    switch: SwitchCorner,
    bulk: BulkCapacitor,
    climb: Climb,
    *,
    leds_on: bool,
    cable_henry: float = CABLE_HENRY,
) -> SpiceProgram:
    """The voltage of the supply climbs evenly. No Pi loads the board: it would lower the peak.

    Results: ``volts``, the peak of +5V, or that of LED_5V if the LEDs are on. They are dark.
    ``across`` is the highest voltage between both sides of the input switch. With the LEDs on,
    ``limits`` is 1 if their switch limits the current already before the climb.
    """
    volts = climb.start.volts
    top_at = FAULT_SECONDS + (climb.end_volts - volts) / climb.volts_per_second
    corners = (0, volts, FAULT_SECONDS, volts, top_at, climb.end_volts)
    board = RunningBoard(
        supply=Supply(
            f"PWL({' '.join(map(str, corners))})",
            source_ohms(climb.start),
            henry=cable_henry,
        ),
        usb=UsbInput.approved().hardest_ringing(),
        switch=switch,
        five_volt_bulk=bulk,
        five_volt_ceramic_farads=_ceramic_farads(FiveVoltRail.approved()),
        leds=LedSupply(LED_LIMIT_AMPS, bulk, led_frame_amps(0)) if leds_on else None,
    )
    end = top_at + 2 * FAULT_SECONDS
    return SpiceProgram(
        "Supply voltage that runs away",
        rows=[*board.rows(), _RUNNING, f".tran {end / 5000} {end}"],
        controls=[
            f"meas tran result_volts max v({'led' if leds_on else 'five'})",
            "let across = v(vbus)-v(five)",
            "meas tran result_across max across",
            *([_limits_before()] if leds_on else []),
        ],
    )


@cache
def highest_runaway_volts(
    bulk: BulkCapacitor,
    climbs: tuple[float, ...],
    *,
    filter_farads: float | None = None,
    leds_on: bool = False,
    cable_henry: float = CABLE_HENRY,
) -> float:
    """The same peak at the worst of the climbs, from the worst normal voltage.

    ``filter_farads`` stands for another capacitor at the over-voltage pin.
    """
    switch = SwitchCorner.typical().latest_trip()
    if filter_farads is not None:
        switch = switch.with_values({Ref.OVERVOLTAGE_FILTER: filter_farads})
    programs = [
        runaway_program(
            switch, bulk, Climb(start, climb), leds_on=leds_on, cable_henry=cable_henry
        ).expect("volts", start.volts, CLIMB_END_VOLTS)
        for start in RUNAWAY_STARTS
        for climb in climbs
    ]
    if leds_on:
        for program in programs:
            program.expect("limits", 0, 0.5)
    return max(run_program(program)["result_volts"] for program in programs)


@dataclass(frozen=True)
class JumpPeaks:
    """The highest volts of +5V, and between both sides of the input switch."""

    five_volts: float
    across_switch: float


@cache
def jump_peaks() -> JumpPeaks:
    """A supply that jumps to 20 V, with the worst cable and from the worst normal voltage.

    A bad C1 lets +5V rise most, and a new one keeps the most voltage on the input switch.
    """
    switch = SwitchCorner.typical().latest_trip()
    results = [
        run_program(
            runaway_program(
                switch,
                bulk,
                Climb(start, JUMP_VOLTS_PER_SECOND, WRONG_SUPPLY_VOLTS),
                leds_on=False,
                cable_henry=henry,
            )
            .expect("volts", start.volts, WRONG_SUPPLY_VOLTS)
            .expect("across", 0, 1000)
        )
        for bulk in (NEW_BULK, WORN_AND_COLD_BULK)
        for start in RUNAWAY_STARTS
        for henry in CABLES_HENRY
    ]
    return JumpPeaks(
        max(result["result_volts"] for result in results),
        max(result["result_across"] for result in results),
    )


def led_short_program(
    switch: SwitchCorner,
    bulk: BulkCapacitor,
    case: SupplyCase,
    pi_amps: float,
    cable_henry: float = CABLE_HENRY,
) -> SpiceProgram:
    """A short behind the LED switch while the brightest frame shows.

    Results: ``limits``, 1 if the LED switch limits the current already before the short, ``below``,
    the seconds that +5V spends under the voltage at which a Pi has surely reported a low supply,
    and ``after``, +5V in volts at the end.
    """
    board = RunningBoard(
        supply=Supply(f"DC {case.volts}", source_ohms(case), henry=cable_henry),
        usb=UsbInput.approved().hardest_ringing(),
        switch=switch,
        five_volt_bulk=bulk,
        five_volt_ceramic_farads=_ceramic_farads(FiveVoltRail.approved()),
        header_amps=pi_amps + DISPLAY_AMPS + SENSOR_AMPS,
        leds=LedSupply(LED_LIMIT_AMPS, NEW_BULK, LED_FRAME_AMPS_MAX),
    )
    return SpiceProgram(
        "Short on the LED supply",
        rows=[*board.rows(), *_short("led"), _RUNNING, ".tran 50n 0.5m 0 50n"],
        controls=[
            _limits_before(),
            f"let low = v(five) lt {PI_FLOOR_VOLTS}",
            "meas tran result_below integ low",
            "meas tran result_after find v(five) at=0.49m",
        ],
    )


def five_volt_short_program(
    switch: SwitchCorner,
    supply: CurrentLimit,
    cable_henry: float = CABLE_HENRY,
    short_ohms: float = SHORTED_WIRE_OHMS,
    usb: UsbInput | None = None,
) -> SpiceProgram:
    """A short on +5V while the board runs, until the switch is open.

    Results: ``before``, +5V in volts before it, ``vbus``, the peak at the input switch in
    volts, ``peak_amps`` through it, ``low_sense``, the lowest voltage at the pin of the
    low-supply comparator, ``warming`` in kelvin, ``held_amps``, what the supply gives in the
    end, and ``awake``, the lowest supply of the comparators in volts.
    """
    board = RunningBoard(
        supply=Supply(
            f"DC {supply.case.volts}",
            source_ohms(supply.case),
            supply.amps,
            henry=cable_henry,
            capacitor=supply.capacitor,
        ),
        usb=(usb or UsbInput.approved()).hardest_ringing(),
        switch=switch,
        five_volt_bulk=NEW_BULK,
        five_volt_ceramic_farads=_ceramic_farads(FiveVoltRail.approved()),
        header_amps=1.0,
    )
    return SpiceProgram(
        "Short on the +5V supply",
        rows=[
            *board.rows(),
            *_short("five", short_ohms),
            _RUNNING,
            ".tran 50n 5m 0 100n",
        ],
        controls=[
            f"meas tran result_before find v(five) at={0.9 * FAULT_SECONDS}",
            "meas tran result_vbus max v(vbus)",
            "let through_switch = i(vload)",
            "meas tran result_peak_amps max through_switch",
            "meas tran result_low_sense min v(low_sense)",
            "meas tran result_warming max v(warming)",
            "meas tran result_held_amps avg i(lsupply) from=4m to=5m",
            "meas tran result_awake min v(held)",
        ],
    )


def lasting_short_program(
    switch: SwitchCorner,
    supply: CurrentLimit,
    short_ohms: float,
    shorter_wait: float = SHORTER_WAIT,
) -> SpiceProgram:
    """A short on +5V that stays, seen over some tries of the switch to start again.

    Results: ``before``, +5V in volts before it, ``joules``, the heat that one try leaves in
    the transistor, ``warming``, by how many kelvin it warms up in the try, ``lasts``, the
    seconds of the try, ``rest``, those from there to the next one, ``watts``, the average heat
    with the shorter wait, and ``low_sense`` as in `five_volt_short_program`.
    """
    quick = replace(
        switch.with_values(
            {
                Ref.WAIT_CAPACITOR: switch.values[Ref.WAIT_CAPACITOR] / shorter_wait,
                Ref.WAIT_DISCHARGE: switch.values[Ref.WAIT_DISCHARGE] * shorter_wait,
            }
        ),
        sink_amps=switch.sink_amps / shorter_wait,
    )
    board = RunningBoard(
        supply=Supply(
            f"PWL(0 0 {PLUG_SECONDS} {supply.case.volts})",
            source_ohms(supply.case),
            supply.amps,
            capacitor=supply.capacitor,
        ),
        usb=UsbInput.approved().hardest_ringing(),
        switch=quick,
        five_volt_bulk=NEW_BULK,
        five_volt_ceramic_farads=_ceramic_farads(FiveVoltRail.approved()),
        header_amps=1.0,
    )
    begin, end = LASTING_SHORT_AT / shorter_wait, LASTING_SHORT_END / shorter_wait
    first = begin + 0.1 / shorter_wait
    return SpiceProgram(
        "Short on the +5V supply that stays",
        rows=[
            *board.rows(),
            *_short("five", short_ohms, begin),
            f".tran 10u {end} 0 2u uic",
        ],
        controls=[
            f"meas tran result_before find v(five) at={0.99 * begin}",
            "let heat = (v(vbus)-v(five))*i(vload)",
            f"meas tran one when heat=1 td={first} rise=1",
            f"meas tran two when heat=1 td={first} rise=2",
            "meas tran off when heat=1 td=$&one fall=1",
            "let result_lasts = off-one",
            "let result_rest = two-off",
            "let half = (one+two)/2",
            "meas tran result_joules integ heat from=$&one to=$&half",
            "meas tran result_warming max v(warming) from=$&one to=$&half",
            f"meas tran result_watts avg heat from={begin} to={end}",
            f"meas tran result_low_sense min v(low_sense) from={begin} to={end}",
        ],
    )


@dataclass(frozen=True)
class LastingShort:
    """One of the many tries to start into a short, with the whole wait of the board."""

    joules: float
    warming_kelvin: float
    # From the beginning of a try to the beginning of the next one.
    period_seconds: float


def lasting_short(
    switch: SwitchCorner,
    supply: CurrentLimit,
    short_ohms: float,
    shorter_wait: float = SHORTER_WAIT,
) -> LastingShort:
    """Two simulations, because a rest is the wait and then the ramp of the gate.

    Only the wait is shortened. In the second simulation it takes half the time of the first
    one, so the difference tells the two parts of the rest apart.
    """

    def simulated(shorter_wait: float) -> Mapping[str, float]:
        program = lasting_short_program(switch, supply, short_ohms, shorter_wait)
        program.expect("before", 0.95 * supply.case.volts, supply.case.volts)
        program.expect("warming", 5, 1000).expect("joules", 1e-3, 1)
        return run_program(program.expect("lasts", 0, 0.1).expect("rest", 1e-3, 1))

    longer, shorter = simulated(shorter_wait), simulated(2 * shorter_wait)
    wait = 2 * shorter_wait * (longer["result_rest"] - shorter["result_rest"])
    ramp = 2 * shorter["result_rest"] - longer["result_rest"]
    return LastingShort(
        joules=longer["result_joules"],
        warming_kelvin=longer["result_warming"],
        period_seconds=longer["result_lasts"] + wait + ramp,
    )


def vanishing_load_program(
    switch: SwitchCorner,
    bulk: BulkCapacitor,
    case: SupplyCase,
    pi_amps: float,
    cable_henry: float,
) -> SpiceProgram:
    """The Pi, the screen, the sensors and the brightest frame stop at once.

    The current in the cable then lifts the input of the switch. All of the load hangs on +5V,
    because the capacitor of LED_5V would only help. Results: ``before``, +5V in volts before
    it, and ``overvoltage_pin``, the peak at this pin in volts.
    """
    gone = FAULT_SECONDS + 1e-7
    board = RunningBoard(
        supply=Supply(f"DC {case.volts}", source_ohms(case), henry=cable_henry),
        usb=UsbInput.approved().hardest_ringing(),
        switch=switch,
        five_volt_bulk=bulk,
        five_volt_ceramic_farads=_ceramic_farads(FiveVoltRail.approved()),
        header_amps=amps_with_pi(pi_amps, LED_FRAME_AMPS_MAX),
        header_load=f"PWL(0 1 {FAULT_SECONDS} 1 {gone} 0)",
    )
    return SpiceProgram(
        "Load that vanishes",
        rows=[*board.rows(), _RUNNING, ".tran 50n 0.3m 0 50n"],
        controls=[
            f"meas tran result_before find v(five) at={0.9 * FAULT_SECONDS}",
            "meas tran result_overvoltage_pin max v(high_sense)",
        ],
    )


def _limits_before() -> str:
    return f"meas tran result_limits find v(led_short) at={0.9 * FAULT_SECONDS}"


def _short(
    node: str, ohms: float = SHORTED_WIRE_OHMS, at_seconds: float = FAULT_SECONDS
) -> list[str]:
    """A short from ``node`` to ground that stays."""
    return [
        f"Vfault fault 0 PWL(0 0 {at_seconds} 0 {at_seconds + 1e-7} 1)",
        f"Sfault {node} 0 fault 0 shorted OFF",
        f".model shorted sw(vt=0.5 vh=0 ron={ohms} roff=1g)",
    ]
