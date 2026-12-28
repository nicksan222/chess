"""The solver behind the signal levels agrees with circuits that a person can calculate."""

from pcb.board.signals.levels.network import Branch, Link, Network, solve
from pcb.board.signals.levels.pins import Drive, Level, Range


def exactly(value: float) -> Range:
    return value, value


def rounded(value: Range, places: int) -> Range:
    return round(value[0], places), round(value[1], places)


def test_two_resistors_divide_a_supply() -> None:
    # 4.7 kohm up and 10 kohm down leave the 2.24 V of `docs/host.md`.
    up, down = Branch(0, 3.3, exactly(4.7e3)), Branch(0, 0.0, exactly(10e3))
    solution = solve(Network((up, down), (), (0.0,)))
    assert rounded(solution.volts[0], 3) == exactly(2.245)
    assert [round(1e6 * amps) for amps in solution.amps] == [224, 224]


def test_the_worst_ends_of_the_tolerances_are_found() -> None:
    up, down = Branch(0, 3.0, (1e3, 2e3)), Branch(0, 0.0, (1e3, 2e3))
    solution = solve(Network((up, down), (), (0.0,)))
    assert rounded(solution.volts[0], 6) == (1.0, 2.0)
    assert [round(amps, 6) for amps in solution.amps] == [1.5e-3, 1.5e-3]


def test_leakage_moves_a_line_both_ways() -> None:
    solution = solve(Network((Branch(0, 0.0, exactly(47e3)),), (), (10e-6,)))
    assert rounded(solution.volts[0], 6) == (-0.47, 0.47)


def test_a_series_resistor_loses_what_its_load_takes() -> None:
    # 3 V, then 1 kohm in series, then 2 kohm to ground.
    source, load = Branch(0, 3.0, exactly(1e-3)), Branch(1, 0.0, exactly(2e3))
    solution = solve(Network((source, load), (Link(0, 1, exactly(1e3)),), (0.0, 0.0)))
    assert [rounded(volts, 3) for volts in solution.volts] == [
        exactly(3.0),
        exactly(2.0),
    ]


def test_levels_and_outputs_read_as_in_a_data_sheet() -> None:
    assert round(Level(-0.4, of_supply=1).at(3.3), 6) == 2.9
    assert round(Drive(0.4, 4e-3).ohms[1], 6) == 100
