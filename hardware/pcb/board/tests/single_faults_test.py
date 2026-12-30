"""What the board does when one resistor, capacitor or diode of its power circuit fails.

The dangerous failures are those that nobody sees: the board works and a protection is
gone. For each of them `docs/bring-up.md` needs a step that finds it. The supply of 3.3 V
and the capacitors beside the squares are not part of this.

`docs/power.md` says what a broken transistor, reference or comparator does.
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
from pcb.board.power.switch_state import Diode
from pcb.board.tests.board_states import joined_pins
from pcb.board.tests.reading import rewire
from pcb.components.power.signal_diode import SignalDiode
from pcb.harness.components.resistor import ResistorPin
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.signal_diode import SignalDiodePin

DEAD, HARMLESS, SILENT = Outcome.DEAD, Outcome.HARMLESS, Outcome.SILENT

# Every resistor, capacitor and diode of the circuit: when it is open, and when it is shorted.
FAILURES = {
    # The CC contacts: one way round, the plug brings no power.
    "R20": (DEAD, DEAD),
    "R21": (DEAD, DEAD),
    # The divider of the over-voltage comparator. At 0 V it never trips.
    "R4": (SILENT, DEAD),
    "R5": (DEAD, SILENT),
    # Without the filter a spike of the cable may trip it once.
    "C144": (HARMLESS, SILENT),
    # The rocker and the divider of the low-supply comparator. Too much of the supply on it
    # keeps the board on far below 3.7 V.
    "R19": (DEAD, SILENT),
    "R8": (SILENT, DEAD),
    "R6": (DEAD, SILENT),
    "R7": (SILENT, DEAD),
    # Without this filter a rocker that jumps for a moment makes the board start again.
    "C164": (HARMLESS, DEAD),
    # Without its share of +5V the board stops at the voltage at which it starts.
    "R48": (HARMLESS, DEAD),
    # Without the filter a spike on the supply may open the switch once. With a shorted hold
    # capacitor the comparator listens to itself, and the first trip lasts for ever.
    "C154": (HARMLESS, DEAD),
    "C163": (SILENT, DEAD),
    # The supply of the comparators and their reference. A comparator without one of them no
    # longer keeps the switch open, or never lets it close.
    "R47": (DEAD, SILENT),
    "D2": (DEAD, SILENT),
    "C160": (SILENT, DEAD),
    "R43": (DEAD, DEAD),
    # The base of the transistor that opens the switch.
    "R40": (SILENT, SILENT),
    "R41": (DEAD, SILENT),
    "R42": (DEAD, DEAD),
    # The wait before a start. The output of the comparator stands a shorted R44, since it
    # limits its current by itself.
    "C161": (SILENT, DEAD),
    "R44": (SILENT, HARMLESS),
    "D3": (SILENT, DEAD),
    # The gate and its ramp. A shorted C162 ties the gate to +5V, which then never gets up.
    # C165 only adds to the margin of the gate.
    "R45": (DEAD, DEAD),
    "R46": (SILENT, SILENT),
    "C162": (SILENT, DEAD),
    "C165": (HARMLESS, DEAD),
    # The large capacitor at the plug and its damping resistor. What stands behind them stands
    # the ringing without them, see wrong_supply_test.py. A shorted C141 also overheats R33.
    "C141": (HARMLESS, DEAD),
    "R33": (HARMLESS, HARMLESS),
    # Capacitors at the two supplies. The others at the same supply remain.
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
SWITCH_OFF_ROW = "| Down from 5.1 V | Off | 3.73 to 3.96 V |"
TRIP_ROW = "| Further up, **never above 5.75 V** | Off, by the over-voltage trip | 5.53 to 5.71 V |"
WAIT_ROW = "| Down again | On, about half a second later | Just below the last value |"
SHORT_STEP = "about three short pulses a second"
DIODE_STEP = "D2 and D3 with the diode test"
# The words of every step that is needed to find the loss of a duty.
STEPS = {
    "trips when the supply is too high": [TRIP_ROW],
    "switches off when the supply is too low": [SWITCH_OFF_ROW],
    "waits after a supply that was too high": [WAIT_ROW],
    "opens fast when the supply runs away": [
        "| One end of R40 | Its other end | 10 kΩ |"
    ],
    "stays off while 20 V are plugged in": [
        "| One end of R46 | Its other end | 24 kΩ |"
    ],
    "+5V rises slowly": ["`+5V` takes more than 1.3 ms to rise"],
    "rests between two tries on a short": [SHORT_STEP],
    "still judges while a short pulls VBUS down": [
        "| One end of R47 | Its other end | 220 Ω |",
        "| One end of C160 | Its other end, with the meter set to capacitance | About 5 µF |",
        DIODE_STEP,
    ],
    "the LEDs are off while the Pi boots": ["| J1 pin 37 | TP9 | About 48 kΩ |"],
    "the LED switch limits its current": ["| One end of R22 | Its other end | 43 kΩ |"],
    "the LED switch reports a fault": ["| TP8 `+3V3` | J1 pin 36 | 10 kΩ |"],
}

# The other resistors and capacitors of the control strip: those in the signals of the
# screen, of the touch panel, of the LEDs and of the serial console, and the two at the supply
# of the screen.
SIGNAL_PARTS = {
    *("R17", "R18", "R25", "R28", "R29", "R37", "R38", "R9"),
    *("R26", "R27", "R30", "R31", "R32", "R34", "R35", "R36"),
    *(f"R{number}" for number in range(60, 71)),
    *("C151", "C152", "C170"),
}


def power_circuit(board: Board) -> PowerCircuit:
    """Every resistor, capacitor and signal diode of the strip that is not in a signal."""
    resistors = resistor_links(board)
    parts: dict[str, Link | Diode] = {}
    for reference, part in board.strip_parts.items():
        if isinstance(part, SignalDiode):
            anode, cathode = SignalDiodePin.ANODE, SignalDiodePin.CATHODE
            parts[reference.value] = Diode(part.net(anode), part.net(cathode))
        elif reference[0] in "RC" and reference not in SIGNAL_PARTS:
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
        (SWITCH_OFF_ROW, {"R19 shorted", "R8 open", "R7 open"}),
        (WAIT_ROW, {"D3 open"}),
        (SHORT_STEP, {"R41 shorted", "R44 open", "C161 open", "C163 open"}),
        (DIODE_STEP, {"R47 shorted", "C160 open", "D2 shorted"}),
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
        board.strip_parts[Ref.OVERVOLTAGE_BOTTOM],
        {ResistorPin.TERMINAL_B: BoardNet.THREE_VOLTS_THREE},
    )
    assert lost(SEEN, power_circuit(board)) == ["the board starts"]


def test_a_diode_that_is_turned_round_is_found() -> None:
    board = Board()
    rewire(
        board.strip_parts[Ref.OVERVOLTAGE_WAIT_DIODE],
        {
            SignalDiodePin.ANODE: BoardNet.OVERVOLTAGE_N,
            SignalDiodePin.CATHODE: BoardNet.LOW_SUPPLY_SENSE,
        },
    )
    assert lost(SEEN, power_circuit(board)) == ["the board starts"]
