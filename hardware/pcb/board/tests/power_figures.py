"""The tables of docs/power.md as the calculations and simulations give them today."""

from pcb.board.power.contract import rated_watts, resistance
from pcb.board.power.efuse import (
    INPUT_VOLTS_ABSOLUTE_MAX,
    current_limit_amps,
    overvoltage_window,
    startup_amps,
)
from pcb.board.power.led_supply import led_frame_amps, led_limit_amps
from pcb.board.power.rocker import RockerNetwork, load_watts, rocker_thresholds
from pcb.board.power.spread import Spread, total
from pcb.board.power.supply import (
    HIGHEST_AT_PLUG,
    LOW_AT_PLUG,
    LOW_BEHIND_CABLE,
    LOWEST_27W,
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    PI_3B_PEAK_AMPS,
    PI_3B_TYPICAL_AMPS,
    PI_4B_PEAK_AMPS,
    PI_LIMITED_AMPS,
    SupplyCase,
    amps_with_shorted_leds,
    dark_led_volts,
    rail_voltages,
)
from pcb.board.power.supply_faults import (
    CHIP_VOLTS_ABSOLUTE_MAX,
    COLD_BULK,
    FASTER_CLIMBS,
    NEW_BULK,
    PI_FLOOR_VOLTS,
    PI_RIDE_THROUGH_SECONDS,
    PI_VOLTS_ABSOLUTE_MAX,
    SHORTS_OHMS,
    USB_CLIMBS,
    WORN_AND_COLD_BULK,
    WORN_BULK,
    five_volt_short_program,
    highest_runaway_volts,
    led_short_program,
)
from pcb.board.power.usb_input import UsbInput
from pcb.board.power.usb_inrush import FiveVoltRail, plug_program
from pcb.board.power.wrong_supply import WRONG_SUPPLY_VOLTS
from pcb.board.tests.document_tables import Cells
from pcb.harness.base.spice.render.program import run_program
from shared.components.power_supply import POWER_SUPPLY_RATED_AMPERES
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import (
    LED_FRAME_AMPS_MAX,
    SUPPLY_ABSOLUTE_MAX_VOLTS,
    SUPPLY_MIN_VOLTS,
    SUPPLY_RECOMMENDED_MAX_VOLTS,
    WEAK_SUPPLY_FRAME_AMPS_MAX,
)

EFUSE_LIMIT = current_limit_amps(resistance(Ref.EFUSE_CURRENT_LIMIT))
LED_LIMIT = led_limit_amps(resistance(Ref.LED_SWITCH_LIMIT))
INPUT = UsbInput.approved()


def limits() -> Cells:
    window = overvoltage_window(
        resistance(Ref.EFUSE_OVERVOLTAGE_TOP), resistance(Ref.EFUSE_OVERVOLTAGE_BOTTOM)
    )
    rocker = rocker_thresholds(RockerNetwork.approved())
    rail = FiveVoltRail.approved()
    farads = total(rail.bulk_farads, rail.ceramic_farads)
    start = startup_amps(rail.slew_volts_per_second, farads)
    figures = {
        "LED frame current, all white": [
            *(f"{step}/31: {led_frame_amps(step):.3f} A" for step in (1, 2, 3)),
            f"Full: {led_frame_amps(31):.2f} A",
        ],
        "Most current of one LED frame": [f"{LED_FRAME_AMPS_MAX:.3f} A"],
        "The same while the supply is weak": [f"{WEAK_SUPPLY_FRAME_AMPS_MAX:.3f} A"],
        "eFuse limit": [f"{_three(EFUSE_LIMIT, 2)} A"],
        "LED switch limit": [f"{_three(LED_LIMIT, 3)} A"],
        "Shorted LEDs plus a 3B at peak": [
            f"{amps_with_shorted_leds(PI_3B_PEAK_AMPS, LED_LIMIT):.2f} A"
        ],
        "Over-voltage trip / restart": [
            f"{_range(window.rising, 3)} V",
            f"{_range(window.falling, 3)} V",
        ],
        "Rocker on / off threshold": [
            f"{_range(rocker.rising, 2)} V",
            f"{_range(rocker.falling, 2)} V",
        ],
        "Start-up current into `+5V`": [
            f"{_range(start, 2)} A",
            f"{start.typical:.2f} A",
        ],
    }
    return {f"{row} | Value": cell for row, cell in figures.items()}


def _three(spread: Spread, places: int) -> str:
    values = (spread.minimum, spread.typical, spread.maximum)
    return " / ".join(f"{value:.{places}f}" for value in values)


def _range(spread: Spread, places: int) -> str:
    return f"{spread.minimum:.{places}f} to {spread.maximum:.{places}f}"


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


def moments() -> Cells:
    wrong = f"{WRONG_SUPPLY_VOLTS:.0f} V"
    watts = load_watts(RockerNetwork.approved(), WRONG_SUPPLY_VOLTS).maximum
    at_the_input = f"{INPUT_VOLTS_ABSOLUTE_MAX:.0f} V"
    pi = f"{PI_VOLTS_ABSOLUTE_MAX} V"
    chips = f"{CHIP_VOLTS_ABSOLUTE_MAX:.0f} V"
    leds = f"{SUPPLY_ABSOLUTE_MAX_VOLTS} V"
    rows = {
        "Cable plugged in, highest supply with ripple": (
            [f"{_plug_volts(HIGHEST_AT_PLUG.ripple_crest.volts):.1f} V"],
            [at_the_input],
        ),
        "Supply runs away": ([_runaway_volts(USB_CLIMBS)], [pi]),
        "Supply runs away, LEDs on": (
            [_runaway_volts(USB_CLIMBS, leds_on=True)],
            [leds],
        ),
        "Supply jumps faster than USB allows": (
            [_runaway_volts(FASTER_CLIMBS)],
            [pi, chips],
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
        "Short on `+5V`": (
            _five_volt_short(),
            [at_the_input, f"{POWER_SUPPLY_RATED_AMPERES:.0f} A"],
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
    program = plug_program(INPUT.quickest_trip(), supply_volts)
    return run_program(program.expect("vbus", 0, 100))["result_vbus"]


def _runaway_volts(climbs: tuple[float, ...], *, leds_on: bool = False) -> str:
    highest = highest_runaway_volts(INPUT, WORN_AND_COLD_BULK, climbs, leds_on=leds_on)
    return f"{highest:.2f} V"


def _trough_volts(case: SupplyCase) -> str:
    rails = rail_voltages(case.ripple_trough, PI_LIMITED_AMPS, LED_FRAME_AMPS_MAX)
    return f"{rails.farthest_led:.3f} V"


def _longest_dip_seconds() -> float:
    loads = ((NOMINAL, PI_3B_PEAK_AMPS), (LOWEST_BEHIND_CABLE, PI_LIMITED_AMPS))
    programs = [
        led_short_program(INPUT, bulk, case, pi_amps).expect("below", 0, 1)
        for bulk in (NEW_BULK, COLD_BULK, WORN_BULK)
        for case, pi_amps in loads
    ]
    return max(run_program(program)["result_below"] for program in programs)


def _five_volt_short() -> list[str]:
    usb, limit = INPUT.latest_trip(), EFUSE_LIMIT.maximum
    programs = [
        five_volt_short_program(usb, limit, HIGHEST_AT_PLUG, short_ohms=ohms)
        for ohms in SHORTS_OHMS
    ]
    results = [
        run_program(program.expect("vbus", 0, 100).expect("held_amps", 0, 100))
        for program in programs
    ]
    volts = max(result["result_vbus"] for result in results)
    amps = max(result["result_held_amps"] for result in results)
    return [f"{volts:.1f} V", f"{amps:.2f} A"]
