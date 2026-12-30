"""What a ribbon that is plugged wrong can do to the Pi, to this board and to the screen.

Two of the three mistakes harm nothing. The third puts 5 V on the ground of the screen: that may
cost the screen, and the Pi if the board stays on. The levels of a screen that is plugged right
are in `signal_levels_test.py`.
"""

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.power.spread import Spread
from pcb.board.signals import wrong_plug
from pcb.board.signals.levels.attached import MODULE_BUFFER_MOST_VOLTS
from pcb.board.signals.levels.raspberry_pi import (
    PI_ABSORBS_AMPS,
    PI_SURVIVES_AMPS,
    PI_SURVIVES_TOGETHER_AMPS,
)
from pcb.board.signals.wrong_plug import (
    BUFFER_CLAMP_AMPS,
    BUS,
    CHIP_SUPPLY_VOLTS,
    LINES,
    OUTPUTS,
    TOUCH_CHIP_AMPS,
    TRIPPED_FUSE_OHMS,
    Currents,
    Plug,
    Situation,
    currents,
)
from pcb.harness import NetConnection
from shared.components.screen_fuse import (
    SCREEN_FUSE_HOLD_AMPS,
    SCREEN_FUSE_OHMS,
    SCREEN_FUSE_TRIP_AMPS,
)
from shared.electronics.display_connector import DisplayConnectorPin as Pin
from shared.electronics.references import ComponentReference as Ref

DOCS = Path(__file__).resolve().parents[4] / "docs"
DRIVEN = (*OUTPUTS, *BUS)
HARMLESS = (Plug.TURNED, Plug.FIVE_VOLTS_FREE)
HARMFUL = Plug.FIVE_VOLTS_ON_GROUND
PI_OFF = Situation(pi_volts=0.0)
# The input of the module that takes the short circuit of the harmful mistake.
SHORTED_INPUT = f"ground{Pin.DISPLAY_SELECT_N}"
RAILS = {
    net.label
    for net in (BoardNet.GROUND, BoardNet.THREE_VOLTS_THREE, BoardNet.SCREEN_5V)
}


def situations() -> Iterator[Situation]:
    """The Pi off, all lines alike, and each line alone against all others."""
    yield PI_OFF
    yield Situation()
    yield Situation(high=DRIVEN)
    for one in DRIVEN:
        yield Situation(high=(one,))
        yield Situation(high=tuple(pin for pin in DRIVEN if pin is not one))


def most_pin_amps(found: Currents) -> float:
    return max(map(abs, found.pi.values()))


def pi_is_spared(now: Situation, found: Currents) -> bool:
    """Every pin alone and all of them together stay within what a Pi may carry."""
    one_pin = PI_SURVIVES_AMPS if now.pi_volts else PI_ABSORBS_AMPS
    return (
        most_pin_amps(found) < one_pin and found.pi_together < PI_SURVIVES_TOGETHER_AMPS
    )


def test_every_mistake_moves_every_wire() -> None:
    reached = {
        plug: {str(pin): plug.reaches(pin) for pin in Pin if plug.reaches(pin)}
        for plug in Plug
    }
    assert reached[Plug.RIGHT] == {str(pin): pin for pin in Pin}
    assert reached[Plug.TURNED]["1"] is Pin.CARD_SELECT_N
    assert len(reached[Plug.TURNED]) == len(Pin)
    assert "1" not in reached[Plug.FIVE_VOLTS_FREE]
    assert reached[Plug.FIVE_VOLTS_FREE]["2"] is Pin.FIVE_VOLTS
    assert reached[Plug.FIVE_VOLTS_ON_GROUND]["1"] is Pin.GROUND
    assert "14" not in reached[Plug.FIVE_VOLTS_ON_GROUND]


def test_a_right_plug_gives_the_screen_its_supplies_and_nothing_else_flows() -> None:
    """The model itself: a short circuit in it would make every mistake look harmless."""
    for now in situations():
        found = currents(Plug.RIGHT, now)
        assert abs(found.chip_supply_volts - 3.3) < 0.01
        # Four pull-ups of 10 kohm: two to 5 V and two to 3.3 V.
        assert abs(found.fuse) < 2e-3
        assert max(found.module.values()) < 1e-6
        assert most_pin_amps(found) < 1e-3


def nets_by_part() -> dict[str, dict[str, str]]:
    """The net of each connected pin, by the reference of its part."""
    nets: defaultdict[str, dict[str, str]] = defaultdict(dict)
    for part in Board().components():
        for endpoint, connection in part.pin_connections():
            if isinstance(connection, NetConnection):
                nets[endpoint.reference][endpoint.pin] = connection.net.label
    return nets


@pytest.mark.parametrize("pin", LINES)
def test_the_model_has_the_resistors_of_the_board(pin: Pin) -> None:
    """Every resistor on the way from J5 to the Pi, also behind the MOSFET of a touch line."""
    nets = nets_by_part()
    line, found = {nets[Ref.DISPLAY_CONNECTOR][pin]}, set[str]()
    joints = {
        reference: set(ends.values()) - RAILS
        for reference, ends in nets.items()
        if reference[0] in "RQ"
    }
    while more := {
        reference
        for reference, ends in joints.items()
        if reference not in found and len(ends) == 2 and ends & line
    }:
        found |= more
        line = line.union(*(joints[each] for each in more))
    assert {each for each in found if each[0] == "R"} == set(LINES[pin])


@pytest.mark.parametrize("plug", HARMLESS)
def test_two_of_the_mistakes_harm_neither_the_pi_nor_the_screen(plug: Plug) -> None:
    for now in situations():
        found = currents(plug, now)
        assert pi_is_spared(now, found)
        assert abs(found.fuse) < SCREEN_FUSE_HOLD_AMPS
        assert max(found.module.values()) < BUFFER_CLAMP_AMPS
        assert max(found.input_volts.values()) < MODULE_BUFFER_MOST_VOLTS
        waiting = currents(plug, replace(now, chip_amps=TOUCH_CHIP_AMPS))
        assert waiting.chip_supply_volts < CHIP_SUPPLY_VOLTS


def test_only_its_own_chips_hold_the_supply_of_a_screen_that_is_turned_round() -> None:
    """The pull-ups lift it, but they pass less than the touch controller takes."""
    volts = [currents(Plug.TURNED, now).chip_supply_volts for now in situations()]
    assert max(volts) > CHIP_SUPPLY_VOLTS


@pytest.mark.parametrize("fuse_ohms", SCREEN_FUSE_OHMS)
def test_five_volts_on_the_ground_of_the_screen_trip_the_fuse(fuse_ohms: float) -> None:
    """The one mistake that may cost the screen: far too much for an input of its buffer."""
    for now in situations():
        found = currents(HARMFUL, replace(now, fuse_ohms=fuse_ohms))
        assert found.fuse > 2 * SCREEN_FUSE_TRIP_AMPS
        assert found.module[SHORTED_INPUT] > 10 * BUFFER_CLAMP_AMPS


def test_the_tripped_fuse_spares_the_pi() -> None:
    for now in situations():
        tripped = replace(now, fuse_ohms=TRIPPED_FUSE_OHMS)
        found = currents(HARMFUL, tripped)
        assert found.fuse < SCREEN_FUSE_HOLD_AMPS
        assert pi_is_spared(tripped, found)


def test_no_pin_of_a_running_pi_carries_too_much_whatever_has_burned() -> None:
    """Without the short circuit the fuse may recover, and 5 V stay on the module's ground."""
    for now in situations():
        for burned in ((), (SHORTED_INPUT,)):
            for fuse_ohms in (now.fuse_ohms, TRIPPED_FUSE_OHMS):
                later = replace(now, burned=burned, fuse_ohms=fuse_ohms)
                assert most_pin_amps(currents(HARMFUL, later)) < PI_SURVIVES_AMPS


def test_a_burned_input_leaves_the_pi_in_danger_until_the_board_is_off() -> None:
    """All pins together carry too much then, and no fuse ends it. So the pages must warn."""
    burned = [
        currents(HARMFUL, replace(now, burned=(SHORTED_INPUT,)))
        for now in (PI_OFF, Situation())
    ]
    assert not any(map(pi_is_spared, (PI_OFF, Situation()), burned))
    assert max(found.fuse for found in burned) < SCREEN_FUSE_HOLD_AMPS

    together = max(found.pi_together for found in burned)
    short = max(currents(HARMFUL, now).fuse for now in situations())
    assumptions = (DOCS / "pcb-assumptions.md").read_text(encoding="utf-8")
    assert f"up to {short:.1f} A flow through an input" in assumptions
    assert f"up to {together:.2f} A flow into the Pi" in assumptions
    steps = (DOCS / "bring-up.md").read_text(encoding="utf-8")
    assert "**switch off at once**" in steps


def test_smaller_resistors_at_the_ribbon_would_not_protect_the_pi(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def weaker(_: Ref) -> Spread:
        return Spread.within(270.0, 0.01)

    monkeypatch.setattr(wrong_plug, "resistance", weaker)
    burned = Situation(burned=(SHORTED_INPUT,))
    assert most_pin_amps(currents(HARMFUL, burned)) > PI_SURVIVES_AMPS
