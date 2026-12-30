"""Every resistor and capacitor stays inside the rating of its maker in every state.

The ratings are typed from the makers' sheets, by ordering code. The voltages are steady
ones: nothing here speaks about the short peaks while a cable is plugged in.
"""

import math
from dataclasses import dataclass

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.board_states import STATES, joined_pins, state_volts
from pcb.board.tests.reading import placed_parts, rewire
from pcb.harness.components.resistor import Resistor
from shared.electronics.references import ComponentReference as Ref


@dataclass(frozen=True)
class Rating:
    """The highest voltage and, of a resistor, the most heat up to 70 C around it."""

    volts: float
    watts: float = 0.0


# By the start of the ordering code: series, size, and power.
RESISTORS = {
    # Yageo RC_L V.12, tables 2 and 3 (pages 5 and 6): 07 stands for the standard power, and
    # 7W for twice as much.
    "RC0603FR-07": Rating(75, 0.1),
    "RC1206FR-07": Rating(200, 0.25),
    "RC1206FR-7W": Rating(200, 0.5),
    # Vishay CRCW-HP (document 20043, page 1). Its pulse is judged in `input_damping_test.py`.
    "CRCW12061R0": Rating(200, 0.75),
    # Yageo RT V.16, table 2 (page 5).
    "RT0603BRD07": Rating(75, 0.1),
}
CAPACITORS = {
    # Yageo X7R V.26, page 2: the 9 before "BB" stands for 50 V.
    "CC0603KRX7R9BB104": Rating(50),
    "CC0603KRX7R9BB103": Rating(50),
    "CC0603KRX7R9BB332": Rating(50),
    "CC0603KRX7R9BB102": Rating(50),
    # Samsung MLCC catalogue, page 4: the A behind the tolerance K stands for 25 V.
    "CL21A475KAQNNNE": Rating(25),
    "CL21A106KAYNNNE": Rating(25),
    # Rubycon ZLH, page 2.
    "16ZLH470MEFC8X11.5": Rating(16),
}


@dataclass(frozen=True)
class Stress:
    """What one part carries in one state, beside its rating."""

    state: str
    volts: float
    watts: float
    rating: Rating

    @property
    def is_too_much(self) -> bool:
        return self.volts > self.rating.volts or self.watts > self.rating.watts


def rating_of(ordering_code: str) -> Rating:
    """The entry of the table. A code without one raises a KeyError."""
    return CAPACITORS.get(ordering_code) or RESISTORS[ordering_code[:11]]


def overloads(board: Board) -> dict[str, Stress]:
    """The parts that leave their rating, each with the state that is worst for it."""
    # The low end of the tolerance takes the most power.
    least_ohms = {
        part.reference: part.resistance_ohms * (1 - part.tolerance_percent / 100)
        for part in board.components()
        if isinstance(part, Resistor)
    }
    passives = {
        part.reference: (
            joined_pins(part).values(),
            rating_of(part.definition.product.part_number),
        )
        for part in placed_parts(board)
        if part.reference[0] in "RC"
    }
    found: dict[str, Stress] = {}
    for state in STATES:
        for volts in state_volts(board, state):
            for reference, (nets, rating) in passives.items():
                first, second = (volts[net] for net in nets)
                across = abs(first - second)
                watts = across**2 / least_ohms.get(reference, math.inf)
                stress = Stress(state.name, across, watts, rating)
                highest = found[reference].volts if reference in found else 0.0
                if stress.is_too_much and across > highest:
                    found[reference] = stress
    return found


def test_every_resistor_and_capacitor_stays_inside_its_rating() -> None:
    assert overloads(Board()) == {}


def test_the_load_of_the_rocker_needs_more_than_the_standard_power(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # With a 20 V supply on the plug and the rocker on.
    monkeypatch.setitem(RESISTORS, "RC1206FR-7W", RESISTORS["RC1206FR-07"])
    found = overloads(Board())
    assert found.keys() == {"R8"}
    assert found["R8"].state.startswith("wrong supply")
    assert round(found["R8"].watts, 2) == 0.27


@pytest.mark.parametrize(
    ("part", "net"),
    [
        # The 16 V can where a wrong supply brings 20 V.
        (Ref.FIVE_VOLT_BULK, BoardNet.VBUS),
        # A 1 kohm resistor of the smaller size at the load of the rocker.
        (Ref.BACKLIGHT_PULL_DOWN, BoardNet.ROCKER_ON),
    ],
)
def test_a_part_on_a_net_that_is_too_much_for_it_is_found(
    part: Ref, net: BoardNet
) -> None:
    board = Board()
    placed = board.strip_parts[part]
    rewire(placed, {next(iter(placed.pins)): net})
    assert part in overloads(board)


def test_a_part_without_a_rating_is_found() -> None:
    # The 10 uF capacitor for 6.3 V.
    with pytest.raises(KeyError):
        rating_of("CL21A106KQYNNNE")
