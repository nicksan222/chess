"""The tables of docs/power.md as the calculations and simulations give them today."""

from dataclasses import replace

from pcb.board.power.contract import rated_watts, resistance
from pcb.board.power.input_switch import (
    COMPARATOR_VOLTS_MAX,
    DRAIN_SOURCE_VOLTS_MAX,
    JUNCTION_C_MAX,
    approved_overvoltage_window,
)
from pcb.board.power.led_supply import led_frame_amps, led_limit_amps
from pcb.board.power.rocker import RockerNetwork, load_watts, rocker_thresholds
from pcb.board.power.running_board import CABLES_HENRY
from pcb.board.power.spread import Spread
from pcb.board.power.supply import (
    HIGHEST_AT_PLUG,
    LOW_AT_PLUG,
    LOW_BEHIND_CABLE,
    LOWEST_27W,
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    PATH_AMPS,
    PI_3B_PEAK_AMPS,
    PI_3B_TYPICAL_AMPS,
    PI_4B_PEAK_AMPS,
    PI_5_COOLED_AMPS,
    PI_5_IDLE_AMPS,
    PI_5_PEAK_AMPS,
    PI_5_THROTTLED_AMPS,
    PI_LIMITED_AMPS,
    SupplyCase,
    amps_with_pi,
    amps_with_shorted_leds,
    dark_led_volts,
    rail_voltages,
)
from pcb.board.power.supply_faults import (
    CHIP_VOLTS_ABSOLUTE_MAX,
    COLD_BULK,
    HIGHEST_15W,
    HIGHEST_27W,
    NEW_BULK,
    PI_FLOOR_VOLTS,
    PI_RIDE_THROUGH_SECONDS,
    PI_VOLTS_ABSOLUTE_MAX,
    SHORTS_OHMS,
    STRONG_15W,
    STRONG_27W,
    USB_CLIMBS,
    WEAK_15W,
    WORN_AND_COLD_BULK,
    WORN_BULK,
    five_volt_short_program,
    highest_runaway_volts,
    jump_peaks,
    led_short_program,
)
from pcb.board.power.switch_model import (
    HIGH_TRANSISTOR,
    LOW_TRANSISTOR,
    TYPICAL_TRANSISTOR,
    SwitchCorner,
)
from pcb.board.power.usb_input import UsbInput
from pcb.board.power.usb_inrush import (
    WRONG_SUPPLY_VOLTS,
    FiveVoltRail,
    plug_program,
    start_program,
)
from pcb.board.tests.document_tables import Cells
from pcb.board.tests.short_circuit_test import RIDDEN_THROUGH
from pcb.board.tests.switch_heat_test import hottest_mix_c, lasting_short_c
from pcb.harness.base.spice.render.program import run_program
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import (
    LED_FRAME_AMPS_MAX,
    SUPPLY_ABSOLUTE_MAX_VOLTS,
    SUPPLY_MIN_VOLTS,
    SUPPLY_RECOMMENDED_MAX_VOLTS,
    WEAK_SUPPLY_FRAME_AMPS_MAX,
)

LED_LIMIT = led_limit_amps(resistance(Ref.LED_SWITCH_LIMIT))
INPUT = UsbInput.approved()
SWITCH = SwitchCorner.typical()


def limits() -> Cells:
    window = approved_overvoltage_window()
    rocker = rocker_thresholds(RockerNetwork.approved())
    least, typical, most = _start_amps()
    figures = {
        "LED frame current, all white": [
            *(f"{step}/31: {led_frame_amps(step):.3f} A" for step in (1, 2, 3)),
            f"Full: {led_frame_amps(31):.2f} A",
        ],
        "Most current of one LED frame": [f"{LED_FRAME_AMPS_MAX:.3f} A"],
        "The same while the supply is weak": [f"{WEAK_SUPPLY_FRAME_AMPS_MAX:.3f} A"],
        "LED switch limit": [f"{_three(LED_LIMIT, 3)} A"],
        "Shorted LEDs plus a 3B at peak": [
            f"{amps_with_shorted_leds(PI_3B_PEAK_AMPS, LED_LIMIT):.2f} A",
            f"{PATH_AMPS:.0f} A",
        ],
        "The same with a 5 at peak": [
            f"{amps_with_shorted_leds(PI_5_PEAK_AMPS, LED_LIMIT):.2f} A"
        ],
        "Over-voltage trip": [f"{_range(window, 3)} V"],
        "Supply that starts / stops the board": [
            f"{_range(rocker.rising, 2)} V",
            f"{_range(rocker.falling, 2)} V",
        ],
        "Peak from the supply while the board starts": [
            f"{least:.1f} to {most:.1f} A",
            f"{typical:.1f} A",
        ],
    }
    return {f"{row} | Value": cell for row, cell in figures.items()}


def _three(spread: Spread, places: int) -> str:
    values = (spread.minimum, spread.typical, spread.maximum)
    return " / ".join(f"{value:.{places}f}" for value in values)


def _range(spread: Spread, places: int) -> str:
    return f"{spread.minimum:.{places}f} to {spread.maximum:.{places}f}"


def _start_amps() -> tuple[float, float, float]:
    """With a Pi that starts at once, for the least, the typical and the most sudden switch."""
    least, typical, most = (
        run_program(
            start_program(
                FiveVoltRail.approved(),
                replace(SWITCH, transistor=transistor),
                NOMINAL,
                WEAK_15W.amps,
            ).expect("amps", 0, WEAK_15W.amps)
        )["result_amps"]
        for transistor in (HIGH_TRANSISTOR, TYPICAL_TRANSISTOR, LOW_TRANSISTOR)
    )
    return least, typical, most


def voltages() -> Cells:
    supplies = {
        f"{NOMINAL.volts:.2f} V nominal, cable loss": NOMINAL,
        f"{LOW_AT_PLUG.volts:.3f} V at the plug": LOW_AT_PLUG,
        f"{LOW_BEHIND_CABLE.volts:.3f} V, cable loss on top": LOW_BEHIND_CABLE,
        f"{LOWEST_BEHIND_CABLE.volts:.3f} V, cable loss on top": LOWEST_BEHIND_CABLE,
        "Same, 27 W supply": LOWEST_27W,
    }
    loads = {
        f"Pi held to {PI_LIMITED_AMPS:.2f} A": PI_LIMITED_AMPS,
        f"3B typical, {PI_3B_TYPICAL_AMPS:.2f} A": PI_3B_TYPICAL_AMPS,
        f"3B peak, {PI_3B_PEAK_AMPS:.2f} A, no limit": PI_3B_PEAK_AMPS,
        f"4B peak, {PI_4B_PEAK_AMPS:.2f} A, no limit": PI_4B_PEAK_AMPS,
    }
    return {
        f"{supply} | {load}": [_pi_and_led(case, amps)]
        for supply, case in supplies.items()
        for load, amps in loads.items()
    }


def _pi_and_led(case: SupplyCase, pi_amps: float) -> str:
    rails = rail_voltages(case, pi_amps, LED_FRAME_AMPS_MAX)
    return f"{rails.pi:.3f} / {rails.farthest_led:.3f}"


def raspberry_pi_5() -> Cells:
    supplies = {
        f"{case.volts:.2f} V supply": case for case in (NOMINAL, LOWEST_BEHIND_CABLE)
    }
    loads = {
        "Idle": PI_5_IDLE_AMPS,
        "Every core busy, hot and slowed down": PI_5_THROTTLED_AMPS,
        "Every core busy, with a fan": PI_5_COOLED_AMPS,
        "Highest peak": PI_5_PEAK_AMPS,
    }
    amps = {
        f"{load} | {column}": [f"{value:.2f} A"]
        for load, pi_amps in loads.items()
        for column, value in {
            "Pi": pi_amps,
            "Whole board": amps_with_pi(pi_amps, LED_FRAME_AMPS_MAX),
        }.items()
    }
    return amps | {
        f"{load} | {supply}": [_pi_and_led(case, pi_amps)]
        for load, pi_amps in loads.items()
        for supply, case in supplies.items()
    }


def moments() -> Cells:
    wrong = f"{WRONG_SUPPLY_VOLTS:.0f} V"
    watts = load_watts(RockerNetwork.approved(), WRONG_SUPPLY_VOLTS).maximum
    at_the_input = f"{COMPARATOR_VOLTS_MAX:.0f} V"
    pi = f"{PI_VOLTS_ABSOLUTE_MAX} V"
    chips = f"{CHIP_VOLTS_ABSOLUTE_MAX:.0f} V"
    leds = f"{SUPPLY_ABSOLUTE_MAX_VOLTS} V"
    jump = jump_peaks()
    hottest = f"{JUNCTION_C_MAX:.0f} °C"
    rows = {
        "Cable plugged in, highest supply with ripple": (
            [f"{_plug_volts(HIGHEST_AT_PLUG.ripple_crest.volts):.1f} V"],
            [at_the_input],
        ),
        "Supply runs away": ([_runaway_volts()], [pi]),
        "Supply runs away, LEDs on": ([_runaway_volts(leds_on=True)], [leds]),
        f"Supply jumps to {wrong}": (
            [f"{jump.five_volts:.1f} V", f"{jump.across_switch:.0f} V"],
            [pi, chips, f"{DRAIN_SOURCE_VOLTS_MAX:.0f} V"],
        ),
        "Dark LEDs, highest supply": (
            [
                f"{dark_led_volts(HIGHEST_AT_PLUG):.3f} V",
                f"{dark_led_volts(HIGHEST_AT_PLUG.ripple_crest):.3f} V",
            ],
            [leds, f"{SUPPLY_RECOMMENDED_MAX_VOLTS} V"],
        ),
        "Farthest LED, lowest 15 W supply with ripple": (
            [_trough_volts(LOWEST_BEHIND_CABLE)],
            [f"{SUPPLY_MIN_VOLTS} V"],
        ),
        "Farthest LED, lowest 27 W supply with ripple": (
            [_trough_volts(LOWEST_27W)],
            [f"{SUPPLY_MIN_VOLTS} V"],
        ),
        "Short at the LEDs": (
            [f"{PI_FLOOR_VOLTS:.2f} V", f"{1e6 * _longest_dip_seconds():.0f} µs"],
            [f"{1e6 * PI_RIDE_THROUGH_SECONDS:.0f} µs"],
        ),
        "Short on `+5V`": ([f"{_five_volt_short_volts():.0f} V"], [at_the_input]),
        "Short on `+5V` that stays, 15 W supply": (
            [
                f"{hottest_mix_c(HIGHEST_15W):.0f} °C",
                f"{lasting_short_c(SWITCH, STRONG_15W):.0f} °C",
            ],
            [hottest],
        ),
        "Short on `+5V` that stays, 27 W supply": (
            [
                f"{hottest_mix_c(HIGHEST_27W):.0f} °C",
                f"{lasting_short_c(SWITCH, STRONG_27W):.0f} °C",
            ],
            [hottest],
        ),
        f"Live source of {wrong} plugged in": (
            [f"{_plug_volts(WRONG_SUPPLY_VOLTS):.1f} V"],
            [at_the_input],
        ),
        f"Source of {wrong}, rocker closed": (
            [f"{watts:.2f} W"],
            [f"{rated_watts(Ref.ROCKER_LOAD)} W"],
        ),
    }
    return {
        f"{row} | {column}": figures
        for row, cells in rows.items()
        for column, figures in zip(("Result", "Limit"), cells, strict=True)
    }


def _plug_volts(supply_volts: float) -> float:
    """The peak at the input switch, on the worst cable.

    A transistor that conducts for a moment calms the ringing, so the typical one counts too.
    """
    programs = (
        plug_program(INPUT.hardest_ringing(), switch, supply_volts, henry).expect(
            "vbus", 0, 100
        )
        for switch in (SWITCH, SWITCH.latest_trip())
        for henry in CABLES_HENRY
    )
    return max(run_program(program)["result_vbus"] for program in programs)


def _runaway_volts(*, leds_on: bool = False) -> str:
    highest = highest_runaway_volts(WORN_AND_COLD_BULK, USB_CLIMBS, leds_on=leds_on)
    return f"{highest:.2f} V"


def _trough_volts(case: SupplyCase) -> str:
    rails = rail_voltages(case.ripple_trough, PI_LIMITED_AMPS, LED_FRAME_AMPS_MAX)
    return f"{rails.farthest_led:.3f} V"


def _longest_dip_seconds() -> float:
    programs = (
        led_short_program(SWITCH.quickest_trip(), bulk, case, pi_amps, henry)
        for bulk in (NEW_BULK, COLD_BULK, WORN_BULK, WORN_AND_COLD_BULK)
        for case, pi_amps in RIDDEN_THROUGH.values()
        for henry in CABLES_HENRY
    )
    return max(
        run_program(program.expect("limits", 0, 0.5).expect("below", 0, 1))[
            "result_below"
        ]
        for program in programs
    )


def _five_volt_short_volts() -> float:
    """The cable rings most behind a switch that opens fast. The other corners open later."""
    quickest = SWITCH.quickest_trip()
    programs = (
        five_volt_short_program(quickest, HIGHEST_27W, henry, ohms)
        .expect("before", PI_FLOOR_VOLTS, 100)
        .expect("vbus", 0, 100)
        for henry in CABLES_HENRY
        for ohms in SHORTS_OHMS
    )
    return max(run_program(program)["result_vbus"] for program in programs)
