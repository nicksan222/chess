"""A short circuit while the board runs must not reach the Pi, the supply or the input switch.

Simulated in ngspice with the reaction times of both switches, first at the LEDs, then on +5V.
`power/running_board.py` lists what the model leaves out.
"""

from dataclasses import replace

import pytest

from pcb.board.power.input_switch import (
    COMPARATOR_SUPPLY_VOLTS_MIN,
    COMPARATOR_VOLTS_MAX,
    COMPARATOR_VOLTS_MIN,
    JUNCTION_C_MAX,
    LM393_BIAS_AMPS,
    LM393_OFFSET_VOLTS,
    LM393A_BIAS_AMPS,
    REFERENCE_AMPS_MIN,
    SUBSTITUTE_REFERENCE_VOLTS,
    reference_amps,
    reference_loss_volts,
)
from pcb.board.power.running_board import (
    CABLE_HENRY,
    CABLES_HENRY,
    LONG_CABLE_HENRY,
    BulkCapacitor,
)
from pcb.board.power.supply import (
    AMBIENT_C,
    HIGHEST_AT_PLUG,
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    NOMINAL_27W,
    PI_3B_IDLE_AMPS,
    PI_3B_PEAK_AMPS,
    PI_3B_TYPICAL_AMPS,
    PI_5_PEAK_AMPS,
    PI_LIMITED_AMPS,
    SupplyCase,
)
from pcb.board.power.supply_faults import (
    BENCH_SUPPLY,
    COLD_BULK,
    FAULT_SECONDS,
    HIGHEST_27W,
    NEW_BULK,
    PI_FLOOR_VOLTS,
    PI_RIDE_THROUGH_SECONDS,
    RATED_27W,
    RIDES_THROUGH_VOLTS,
    SHORTED_WIRE_OHMS,
    SHORTS_OHMS,
    WEAK_15W,
    WORN_AND_COLD_BULK,
    WORN_BULK,
    CurrentLimit,
    five_volt_short_program,
    led_short_program,
)
from pcb.board.power.switch_model import (
    CLAMP_GAIN_MIN,
    HIGH_TRANSISTOR,
    LOW_TRANSISTOR,
    SINK_AMPS_MIN,
    SwitchCorner,
)
from pcb.board.power.usb_input import UsbInput
from pcb.harness.base.spice.render.program import run_program
from shared.electronics.references import ComponentReference as Ref

INPUT = UsbInput.approved()
TYPICAL = SwitchCorner.typical()
# With a longer cable the current rises more slowly, a shorter one holds less energy.
WORST_CABLE_HENRY = 0.5e-6
WEAK_CHIPS = replace(TYPICAL, sink_amps=SINK_AMPS_MIN, clamp_gain=CLAMP_GAIN_MIN)
CORNERS = {
    "typical": TYPICAL,
    "high threshold": replace(WEAK_CHIPS, transistor=HIGH_TRANSISTOR),
    "low threshold": replace(WEAK_CHIPS, transistor=LOW_TRANSISTOR),
}


# The supplies and the Pis with which a short at the LEDs only makes a short dip, whatever C1 is
# like and however long the cable is. The current that the LED switch cuts off lifts the input most
# behind the 27 W supply, whose cable resists less, and most of all if the Pi takes little.
RIDDEN_THROUGH = {
    "3B at its peak": (NOMINAL, PI_3B_PEAK_AMPS),
    "idle 3B": (NOMINAL, PI_3B_IDLE_AMPS),
    "27 W supply": (NOMINAL_27W, PI_LIMITED_AMPS),
    "lowest supply": (LOWEST_BEHIND_CABLE, PI_LIMITED_AMPS),
}


def keeps_the_pi_running(
    bulk: BulkCapacitor,
    case: SupplyCase,
    pi_amps: float,
    *,
    switch: SwitchCorner,
    cable_henry: float = CABLE_HENRY,
) -> None:
    program = led_short_program(switch, bulk, case, pi_amps, cable_henry)
    # An LED switch that limits already would not let the first rush of current pass.
    program.expect("limits", 0, 0.5).expect("below", 0, PI_RIDE_THROUGH_SECONDS)
    run_program(program.expect("after", PI_FLOOR_VOLTS, case.volts))


@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
@pytest.mark.parametrize(
    "bulk",
    [NEW_BULK, COLD_BULK, WORN_BULK, WORN_AND_COLD_BULK],
    ids=["new C1", "cold C1", "worn C1", "worn and cold C1"],
)
@pytest.mark.parametrize(
    ("case", "pi_amps"), RIDDEN_THROUGH.values(), ids=RIDDEN_THROUGH
)
def test_a_short_at_the_leds_leaves_the_pi_its_voltage(
    bulk: BulkCapacitor, case: SupplyCase, pi_amps: float, cable_henry: float
) -> None:
    # The current that the LED switch cuts off lifts VBUS, so the first to trip is the worst.
    quickest = TYPICAL.quickest_trip()
    keeps_the_pi_running(bulk, case, pi_amps, switch=quickest, cable_henry=cable_henry)


@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
def test_that_holds_with_the_first_substitutes_of_the_reference_and_the_comparators(
    cable_henry: float,
) -> None:
    # The TLV431B of Diodes and the LM393A of ST, in the case of the test above that lifts VBUS
    # most.
    keeps_the_pi_running(
        WORN_AND_COLD_BULK,
        *RIDDEN_THROUGH["27 W supply"],
        switch=TYPICAL.quickest_trip(SUBSTITUTE_REFERENCE_VOLTS, bias=LM393A_BIAS_AMPS),
        cable_henry=cable_henry,
    )


@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
@pytest.mark.parametrize("bulk", [COLD_BULK, WORN_BULK], ids=["cold C1", "worn C1"])
def test_behind_the_27w_supply_an_idle_pi_keeps_running_unless_c1_is_both(
    bulk: BulkCapacitor, cable_henry: float
) -> None:
    # Said in docs/power.md. The test below has the C1 that is worn and cold.
    keeps_the_pi_running(
        bulk,
        NOMINAL_27W,
        PI_3B_IDLE_AMPS,
        switch=TYPICAL.quickest_trip(),
        cable_henry=cable_henry,
    )


@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
@pytest.mark.parametrize("bulk", [NEW_BULK, WORN_BULK], ids=["new C1", "worn C1"])
@pytest.mark.parametrize(
    "pi_amps",
    [PI_3B_IDLE_AMPS, PI_LIMITED_AMPS, PI_3B_PEAK_AMPS, PI_5_PEAK_AMPS],
    ids=["idle 3B", "held Pi", "3B at its peak", "5 at its peak"],
)
def test_in_a_warm_room_a_higher_supply_leaves_the_pi_its_voltage_too(
    bulk: BulkCapacitor, cable_henry: float, pi_amps: float
) -> None:
    keeps_the_pi_running(
        bulk,
        SupplyCase(RIDES_THROUGH_VOLTS),
        pi_amps,
        switch=TYPICAL.quickest_trip(),
        cable_henry=cable_henry,
    )


@pytest.mark.parametrize(
    ("bulk", "case", "pi_amps", "cable_henry"),
    [
        (
            NEW_BULK,
            HIGHEST_AT_PLUG.ripple_crest,
            PI_3B_PEAK_AMPS,
            WORST_CABLE_HENRY,
        ),
        (
            WORN_AND_COLD_BULK,
            SupplyCase(NOMINAL.volts),
            PI_3B_PEAK_AMPS,
            WORST_CABLE_HENRY,
        ),
        (WORN_AND_COLD_BULK, NOMINAL_27W, PI_3B_IDLE_AMPS, CABLE_HENRY),
        (WORN_AND_COLD_BULK, NOMINAL_27W, PI_3B_TYPICAL_AMPS, CABLE_HENRY),
    ],
    ids=[
        "highest supply",
        "worn and cold C1",
        "27 W supply, idle 3B",
        "27 W supply, 3B at work",
    ],
)
def test_a_short_at_the_leds_may_switch_the_whole_board_off(
    bulk: BulkCapacitor, case: SupplyCase, pi_amps: float, cable_henry: float
) -> None:
    # Said in docs/power.md. The rush before the LED switch limits it lifts the input too far.
    with pytest.raises(ValueError, match="result_below above"):
        keeps_the_pi_running(
            bulk,
            case,
            pi_amps,
            switch=TYPICAL.quickest_trip(),
            cable_henry=cable_henry,
        )


def losing_all_that_the_sheet_allows(switch: SwitchCorner) -> SwitchCorner:
    """The same with a reference that falls as far as it may with so little current."""
    left = switch.overvoltage_pin_volts - reference_loss_volts(NOMINAL.volts)
    return replace(switch, overvoltage_pin_volts=left)


@pytest.mark.parametrize(
    ("switch", "bulk", "case", "pi_amps", "cable_henry"),
    [
        (
            TYPICAL.quickest_trip(offset=LM393_OFFSET_VOLTS, bias=LM393_BIAS_AMPS),
            WORN_AND_COLD_BULK,
            *RIDDEN_THROUGH["27 W supply"],
            CABLE_HENRY,
        ),
        (
            losing_all_that_the_sheet_allows(TYPICAL.quickest_trip()),
            WORN_AND_COLD_BULK,
            *RIDDEN_THROUGH["27 W supply"],
            LONG_CABLE_HENRY,
        ),
        (
            losing_all_that_the_sheet_allows(TYPICAL.quickest_trip()),
            WORN_BULK,
            SupplyCase(RIDES_THROUGH_VOLTS),
            PI_3B_IDLE_AMPS,
            WORST_CABLE_HENRY,
        ),
    ],
    ids=["plain LM393", "reference that loses", "the same in a warm room"],
)
def test_an_earlier_trip_may_switch_the_board_off_in_more_cases(
    switch: SwitchCorner,
    bulk: BulkCapacitor,
    case: SupplyCase,
    pi_amps: float,
    cable_henry: float,
) -> None:
    # Said in docs/power.md and docs/pcb-assumptions.md, and in the file of the comparators. The
    # tests above have the same cases with parts that keep the board on.
    with pytest.raises(ValueError, match="result_below above"):
        keeps_the_pi_running(
            bulk, case, pi_amps, switch=switch, cable_henry=cable_henry
        )


def test_a_divider_of_one_percent_would_switch_the_whole_board_off() -> None:
    early = TYPICAL.quickest_trip().with_values(
        {Ref.OVERVOLTAGE_TOP: 0.99 * 18e3, Ref.OVERVOLTAGE_BOTTOM: 1.01 * 5.1e3}
    )
    with pytest.raises(ValueError, match="result_below above"):
        keeps_the_pi_running(
            WORN_BULK,
            SupplyCase(RIDES_THROUGH_VOLTS),
            PI_3B_PEAK_AMPS,
            switch=early,
            cable_henry=WORST_CABLE_HENRY,
        )


def opens_in_time(
    switch: SwitchCorner,
    supply: CurrentLimit,
    cable_henry: float = CABLE_HENRY,
    short_ohms: float = SHORTED_WIRE_OHMS,
) -> None:
    """Every part keeps its limits, and next to no current is left at the end."""
    program = five_volt_short_program(switch, supply, cable_henry, short_ohms)
    results = run_program(
        program.expect("before", 0.95 * supply.case.volts, supply.case.volts)
        .expect("vbus", 0.9 * supply.case.volts, COMPARATOR_VOLTS_MAX)
        .expect("low_sense", COMPARATOR_VOLTS_MIN, supply.case.volts)
        .expect("warming", 0, JUNCTION_C_MAX - AMBIENT_C)
        .expect("peak_amps", 0, 100)
        .expect("held_amps", 0, 0.1)
        .expect("awake", COMPARATOR_SUPPLY_VOLTS_MIN, supply.case.volts)
    )
    assert reference_amps(results["result_awake"]) > REFERENCE_AMPS_MIN


@pytest.mark.parametrize("short_ohms", SHORTS_OHMS)
@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
@pytest.mark.parametrize("corner", CORNERS)
def test_a_short_on_five_volts_opens_the_input_switch(
    corner: str, cable_henry: float, short_ohms: float
) -> None:
    for supply in (WEAK_15W, HIGHEST_27W, BENCH_SUPPLY):
        opens_in_time(CORNERS[corner], supply, cable_henry, short_ohms)


def test_the_simulated_comparators_begin_with_no_more_than_their_steady_supply() -> (
    None
):
    # A higher start would keep them awake for longer than they really are.
    program = five_volt_short_program(TYPICAL, RATED_27W)
    before = 0.9 * FAULT_SECONDS
    program.controls += [
        "meas tran result_first find v(held) at=1u",
        f"meas tran result_later find v(held) at={before}",
        "let feed = v(vbus)-v(held)",
        f"meas tran result_feed find feed at={before}",
    ]
    results = run_program(
        # Diode D2 and the 220 ohm of R47 take so much off VBUS.
        program.expect("feed", 0.8, 0.9)
        .expect("first", COMPARATOR_SUPPLY_VOLTS_MIN, NOMINAL.volts)
        .expect("later", COMPARATOR_SUPPLY_VOLTS_MIN, NOMINAL.volts)
    )
    assert abs(results["result_first"] - results["result_later"]) < 1e-3


def test_comparators_without_a_supply_of_their_own_would_leave_the_switch_closed() -> (
    None
):
    # The short pulls VBUS so low that they no longer work. The capacitor behind the diode
    # carries them over.
    asleep = TYPICAL.without(Ref.COMPARATOR_SUPPLY)
    with pytest.raises(ValueError, match="result_held_amps above"):
        opens_in_time(asleep, RATED_27W)
