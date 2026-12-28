"""The formula for the loss of capacitance under voltage must follow the maker's curves.

Points read from the chart "DC Bias" on Samsung's product pages, typical values at 25 C. The
curve of a real capacitor may lie lower; no document says by how much.
"""

import pytest

from pcb.board.power.ceramic_bias import INPUT_4U7, RAIL_10U, BiasCurve
from pcb.harness.base.spice.render.program import SpiceProgram, run_program

# The loss in percent at a voltage.
CL21A475KAQNNN = {5.0: 31.8, 10.0: 62.8, 16.0: 78.8, 20.25: 84.1, 25.0: 87.9}
CL21A106KAYNNN = {5.0: 50.3, 5.6: 55.7, 6.3: 60.9}
FIT_PERCENT = 2.0


def worst_error(curve: BiasCurve, points: dict[float, float]) -> float:
    return max(
        abs(100 * (1 - curve.share_left(volts)) - loss)
        for volts, loss in points.items()
    )


@pytest.mark.parametrize(
    ("curve", "points"),
    [(INPUT_4U7, CL21A475KAQNNN), (RAIL_10U, CL21A106KAYNNN)],
    ids=["4.7 uF", "10 uF"],
)
def test_the_formula_follows_the_curve_of_the_maker(
    curve: BiasCurve, points: dict[float, float]
) -> None:
    assert worst_error(curve, points) < FIT_PERCENT


def test_a_curve_of_the_other_capacitor_is_noticed() -> None:
    assert worst_error(RAIL_10U, CL21A475KAQNNN) > FIT_PERCENT


def test_the_simulated_capacitor_loses_the_same_share() -> None:
    """A steady current brings it to 10 V after the charge that the curve adds up to."""
    amps, farads, steps = 1e-3, 4.7e-6, 100
    volts = [10.0 * (step + 0.5) / steps for step in range(steps)]
    coulombs = sum(farads * INPUT_4U7.share_left(at) * 10.0 / steps for at in volts)
    program = SpiceProgram(
        "Charging a ceramic capacitor",
        rows=[
            f"Icharge 0 vbus {amps}",
            f"Cinput vbus 0 Q='{INPUT_4U7.charge(farads, 'v(vbus)')}'",
            ".tran 50u 50m uic",
        ],
        controls=[f"meas tran result_volts find v(vbus) at={coulombs / amps}"],
    )
    run_program(program.expect("volts", 9.99, 10.01))
