"""The eFuse must pass every normal supply and load, and stop what lies beyond.

Calculated from the limits of TI SLVSFC9C. The expected figures are those of section 3 of
the hardware data sheet, to the digits that it states.
"""

from pcb.board.power.contract import capacitance, resistance
from pcb.board.power.efuse import (
    SupplyThresholds,
    current_limit_amps,
    output_slew,
    overvoltage_window,
    startup_amps,
)
from pcb.board.power.spread import Spread
from shared.components.power_supply import POWER_SUPPLY_OUTPUT_VOLTS
from shared.electronics.base import ComponentReference as Ref
from shared.electronics.sk9822 import SUPPLY_ABSOLUTE_MAX_VOLTS


def digits(limits: Spread, places: int) -> tuple[float, float, float]:
    return (
        round(limits.minimum, places),
        round(limits.typical, places),
        round(limits.maximum, places),
    )


def window() -> SupplyThresholds:
    return overvoltage_window(
        resistance(Ref.EFUSE_OVERVOLTAGE_TOP), resistance(Ref.EFUSE_OVERVOLTAGE_BOTTOM)
    )


def lets_the_supply_pass(limits: SupplyThresholds) -> bool:
    """The supply may be 5 % high (its product brief: load regulation)."""
    return limits.rising.minimum > POWER_SUPPLY_OUTPUT_VOLTS * 1.05


def restarts_on_the_supply(limits: SupplyThresholds) -> bool:
    """After a trip, the board only returns once the supply is below the lower window."""
    return limits.falling.minimum > POWER_SUPPLY_OUTPUT_VOLTS


def test_the_overvoltage_window_is_that_of_the_data_sheet() -> None:
    trip, restart = window().rising, window().falling
    assert (round(trip.minimum, 3), round(trip.maximum, 3)) == (5.445, 5.660)
    assert (round(restart.minimum, 3), round(restart.maximum, 3)) == (4.952, 5.166)


def test_a_supply_at_its_upper_limit_passes() -> None:
    assert lets_the_supply_pass(window())
    too_low = overvoltage_window(Spread.within(47e3, 0.001), Spread.within(14e3, 0.001))
    assert not lets_the_supply_pass(too_low)


def test_a_supply_with_its_line_tolerance_on_top_may_trip() -> None:
    # An open risk of the data sheet: 5 % and a further 2 % together reach 5.46 V.
    highest = POWER_SUPPLY_OUTPUT_VOLTS * 1.05 * 1.02
    assert round(highest, 2) == 5.46
    assert window().rising.minimum < highest


def test_the_window_does_not_protect_the_leds_from_a_high_supply() -> None:
    # An open risk of the data sheet: this trip point is no guard for the LED rail.
    assert window().rising.maximum > SUPPLY_ABSOLUTE_MAX_VOLTS


def test_a_tripped_board_may_stay_off_until_the_supply_is_unplugged() -> None:
    # The lowest restart point is below 5.1 V, so a nominal supply may not reach it.
    assert not restarts_on_the_supply(window())
    higher = SupplyThresholds(window().rising, Spread(5.11, 5.2, 5.3))
    assert restarts_on_the_supply(higher)


def test_the_current_limit_is_that_of_the_data_sheet() -> None:
    limit = current_limit_amps(resistance(Ref.EFUSE_CURRENT_LIMIT))
    assert digits(limit, 2) == (2.26, 2.57, 2.82)


def test_the_makers_equation_gives_nearly_the_same_typical_limit() -> None:
    # Equation 5: R = 3334 / I. It gives 2.56 A where the scaled table gives 2.57 A.
    limit = current_limit_amps(resistance(Ref.EFUSE_CURRENT_LIMIT))
    assert abs(limit.typical - 3334 / 1300) < 0.01


def test_a_larger_resistor_lowers_the_current_limit() -> None:
    chosen = current_limit_amps(resistance(Ref.EFUSE_CURRENT_LIMIT))
    larger = current_limit_amps(Spread.within(1650, 0.01))
    assert larger.typical < chosen.typical


# 470 uF at +20 % and 60 uF of ceramics. The data sheet uses it for both of its figures.
DATA_SHEET_LOAD = Spread.exactly(470e-6 * 1.2 + 60e-6)


def test_the_startup_current_is_that_of_the_data_sheet() -> None:
    slew = output_slew(Spread.exactly(10e-9))
    assert round(slew.typical, 6) == 200
    current = startup_amps(slew, DATA_SHEET_LOAD)
    assert (round(current.typical, 2), round(current.maximum, 2)) == (0.12, 0.22)


def test_the_startup_current_with_the_tolerances_of_the_placed_parts() -> None:
    # The data sheet leaves out the tolerance of the 10 nF, and counts 20 uF more
    # ceramics than the board places on +5V. The two nearly cancel at the maximum.
    ceramics = [
        capacitance(reference)
        for reference in (
            Ref.EFUSE_OUTPUT_1,
            Ref.EFUSE_OUTPUT_2,
            Ref.EFUSE_OUTPUT_3,
            Ref.LED_SWITCH_INPUT,
        )
    ]
    bulk = capacitance(Ref.FIVE_VOLT_BULK)
    load = Spread(
        bulk.minimum + sum(part.minimum for part in ceramics),
        bulk.typical + sum(part.typical for part in ceramics),
        bulk.maximum + sum(part.maximum for part in ceramics),
    )
    current = startup_amps(output_slew(capacitance(Ref.EFUSE_SLEW_RATE)), load)
    assert digits(current, 2) == (0.03, 0.10, 0.23)
