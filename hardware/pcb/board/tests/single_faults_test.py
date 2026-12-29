"""What the board does when one resistor or capacitor of its power circuit fails.

The dangerous failures are those that nobody sees: the board works and a protection is
gone. For each of them `docs/bring-up.md` needs a step that finds it. The supply of 3.3 V
and the capacitors beside the squares are not part of this.
"""

import math
from pathlib import Path

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.power.node_voltages import Link, resistor_links
from pcb.board.power.single_faults import (
    SEEN,
    UNSEEN,
    Outcome,
    PowerCircuit,
    lost,
    outcome_of,
)
from pcb.board.tests.board_states import joined_pins
from pcb.board.tests.reading import rewire
from pcb.harness.components.resistor import ResistorPin
from shared.electronics.references import ComponentReference as Ref

DEAD, HARMLESS, SILENT = Outcome.DEAD, Outcome.HARMLESS, Outcome.SILENT

# Every resistor and capacitor of the circuit: when it is open, and when it is shorted.
FAILURES = {
    # The CC contacts: one way round, the plug brings no power.
    "R20": (DEAD, DEAD),
    "R21": (DEAD, DEAD),
    # The divider of the over-voltage pin. At 0 V the eFuse never trips.
    "R4": (SILENT, DEAD),
    "R5": (DEAD, SILENT),
    # Without the filter, a plug that is pushed in while the rocker is on may trip it.
    "C144": (HARMLESS, SILENT),
    # The rocker and the divider of the enable pin. Too much of the supply on this pin
    # keeps the board on far below 3.8 V, and 20 V on the plug destroy the pin.
    "R19": (DEAD, SILENT),
    "R8": (SILENT, DEAD),
    "R6": (DEAD, SILENT),
    "R7": (SILENT, DEAD),
    # Without the filter, a bouncing rocker starts the board several times.
    "C154": (HARMLESS, DEAD),
    # The current limit of the eFuse. Open, it is next to nothing; shorted, the eFuse shuts
    # down (SLVSFC9C, section 7.3.5.3).
    "R3": (DEAD, DEAD),
    # The slow start. Open, the start takes more current than a small supply has.
    "C142": (SILENT, DEAD),
    # The overload timer. In both cases the limit acts without a delay (same section).
    "C143": (HARMLESS, HARMLESS),
    # The fault pin of the eFuse goes to a test pad only.
    "R24": (HARMLESS, HARMLESS),
    # The large capacitor at the plug and its damping resistor. Without them, or with the
    # resistor shorted, a wrong supply rings above the rating of the eFuse. A shorted C141 also
    # overheats R33, see input_damping_test.py.
    "C141": (SILENT, DEAD),
    "R33": (SILENT, SILENT),
    # Capacitors at the three supplies. The others at the same supply remain.
    "C153": (HARMLESS, DEAD),
    **dict.fromkeys(["C2", "C147", "C148", "C1", "C149"], (HARMLESS, DEAD)),
    **dict.fromkeys(["C150", "C140", "C7"], (HARMLESS, DEAD)),
    # The enable pin of the LED switch: its series resistor and its pull-down.
    "R13": (DEAD, HARMLESS),
    "R14": (SILENT, DEAD),
    # The current limit of the LED switch: next to nothing, or none.
    "R22": (DEAD, SILENT),
    # The fault line. Open, the pull-up inside the Pi holds it; shorted, the Pi never reads a
    # fault.
    "R23": (HARMLESS, SILENT),
}

BRING_UP = Path(__file__).parents[4] / "docs/bring-up.md"
SWITCH_OFF_ROW = "| Down from 5.1 V | Off | 3.82 to 4.11 V |"
DAMPING_ROW = "| One end of R33 | Its other end | About 1 Ω"
CAPACITANCE_ROW = "| TP9 `GND`, with the meter set to capacitance |"
# The words of every step that is needed to find the loss of a duty. That the enable pin
# survives 20 V has no step, but a circuit that loses it also switches off too late.
STEPS = {
    "trips when the supply is too high": ["| Further up, **never above 5.7 V** | Off"],
    "switches off when the supply is too low": [SWITCH_OFF_ROW],
    "+5V rises slowly": ["If the supply goes into its limit, switch off"],
    "a wrong supply hardly rings when it is plugged in": [DAMPING_ROW, CAPACITANCE_ROW],
    "the LEDs are off while the Pi boots": ["| J1 pin 37 | TP9 | About 48 kΩ |"],
    "the LED switch limits its current": ["| One end of R22 | Its other end | 43 kΩ |"],
    "the LED switch reports a fault": ["| TP8 `+3V3` | J1 pin 36 | 10 kΩ |"],
}

# The other resistors and capacitors of the control strip: those in the signals of the
# screen, of the touch panel, of the LEDs and of the serial console, and the two at the supply
# of the screen.
SIGNAL_PARTS = {
    *("R17", "R18", "R25", "R28", "R29", "R37", "R38", "R9"),
    *("R26", "R27", "R35", "R36", "R30", "R31", "R32", "R34", "C151", "C152"),
}


def power_circuit(board: Board) -> PowerCircuit:
    """Every resistor and capacitor of the control strip that is not in a signal."""
    resistors = resistor_links(board)
    parts: dict[str, Link] = {}
    for reference, part in board.strip_parts.items():
        if reference[0] in "RC" and reference not in SIGNAL_PARTS:
            first, second = joined_pins(part).values()
            capacitor = Link(first, second, math.inf)
            parts[reference.value] = resistors.get(reference.value, capacitor)
    return PowerCircuit(parts)


CIRCUIT = power_circuit(Board())


def test_the_circuit_without_a_failure_does_all_its_duties() -> None:
    assert not lost(SEEN, CIRCUIT)
    assert not lost(UNSEEN, CIRCUIT)


def test_every_failed_part_has_the_outcome_of_the_table() -> None:
    outcomes = {
        part: (
            outcome_of(CIRCUIT.with_open(part)),
            outcome_of(CIRCUIT.with_short(part)),
        )
        for part in CIRCUIT.parts
    }
    assert outcomes == FAILURES


def failures_without_a_step(page: str) -> set[str]:
    """The failures that nobody sees and that no step on the page finds."""
    measured = {duty for duty, steps in STEPS.items() if all(s in page for s in steps)}
    failed = {
        **{f"{part} open": CIRCUIT.with_open(part) for part in CIRCUIT.parts},
        **{f"{part} shorted": CIRCUIT.with_short(part) for part in CIRCUIT.parts},
    }
    return {
        failure
        for failure, circuit in failed.items()
        if outcome_of(circuit) is SILENT and measured.isdisjoint(lost(UNSEEN, circuit))
    }


def test_bring_up_finds_every_failure_that_nobody_sees() -> None:
    page = BRING_UP.read_text(encoding="utf-8")
    assert not failures_without_a_step(page)


@pytest.mark.parametrize(
    ("row", "failures"),
    [
        (SWITCH_OFF_ROW, {"R19 shorted", "R8 open", "R6 shorted", "R7 open"}),
        (CAPACITANCE_ROW, {"C141 open", "R33 open", "R33 shorted"}),
    ],
)
def test_a_step_that_is_no_longer_on_the_page_is_found(
    row: str, failures: set[str]
) -> None:
    page = BRING_UP.read_text(encoding="utf-8").replace(row, "")
    assert failures_without_a_step(page) == failures


def test_a_divider_on_the_wrong_net_is_found() -> None:
    # The lower end of the over-voltage divider hangs on the 3.3 V of the Pi.
    board = Board()
    rewire(
        board.strip_parts[Ref.EFUSE_OVERVOLTAGE_BOTTOM],
        {ResistorPin.TERMINAL_B: BoardNet.THREE_VOLTS_THREE},
    )
    assert lost(SEEN, power_circuit(board)) == ["the eFuse starts the board"]
