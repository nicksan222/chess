"""The USB-C input: socket, surge clamp, the input switch with its watchers, and the rocker.

    socket --+-- clamp, capacitor --- transistor ---+--- +5V, capacitors
             |                          | gate      |
             +-- over-voltage divider --+           |
             |                          |           |
             +-- 220 ohm -- rocker -- low-supply divider

`docs/power.md` says what each part is for; `board/power` calculates with the same parts.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.placement import place_on_strip
from pcb.components.capacitors.capacitor_1_nanofarad import Capacitor1Nanofarad
from pcb.components.capacitors.capacitor_3_3_nanofarad import Capacitor3Point3Nanofarad
from pcb.components.capacitors.capacitor_4_7_microfarad import (
    Capacitor4Point7Microfarad,
)
from pcb.components.capacitors.capacitor_10_microfarad import Capacitor10Microfarad
from pcb.components.capacitors.capacitor_10_nanofarad import Capacitor10Nanofarad
from pcb.components.capacitors.polarized_capacitor_470_microfarad import (
    PolarizedCapacitor470Microfarad,
)
from pcb.components.connectors.rocker_header_2_pin import RockerHeader2Pin
from pcb.components.connectors.usb_c_receptacle_16_pin import UsbCReceptacle16Pin
from pcb.components.power.dual_comparator import DualComparator
from pcb.components.power.input_transistor import InputTransistor
from pcb.components.power.pnp_transistor import PnpTransistor
from pcb.components.power.shunt_reference import ShuntReference
from pcb.components.power.signal_diode import SignalDiode
from pcb.components.resistors.precision_resistor_5_1_kilohm import (
    PrecisionResistor5Point1Kilohm,
)
from pcb.components.resistors.precision_resistor_18_kilohm import (
    PrecisionResistor18Kilohm,
)
from pcb.components.resistors.resistor_1_kilohm_1206 import Resistor1Kilohm1206
from pcb.components.resistors.resistor_1_ohm_1206 import Resistor1Ohm1206
from pcb.components.resistors.resistor_5_1_kilohm import Resistor5Point1Kilohm
from pcb.components.resistors.resistor_10_kilohm import Resistor10Kilohm
from pcb.components.resistors.resistor_24_kilohm import Resistor24Kilohm
from pcb.components.resistors.resistor_27_kilohm import Resistor27Kilohm
from pcb.components.resistors.resistor_47_kilohm import Resistor47Kilohm
from pcb.components.resistors.resistor_100_kilohm import Resistor100Kilohm
from pcb.components.resistors.resistor_220_ohm import Resistor220Ohm
from pcb.components.resistors.resistor_470_kilohm import Resistor470Kilohm
from pcb.components.tvs_diodes.unidirectional_tvs_20_volt import (
    UnidirectionalTvs20Volt,
)
from shared.electronics.references import ComponentReference as Ref

if TYPE_CHECKING:
    from pcb.board.board import Board


def add_power_entry(board: Board) -> None:
    _add_socket(board)
    _add_input_protection(board)
    _add_transistor(board)
    _add_comparators(board)
    _add_overvoltage_watch(board)
    _add_rocker(board)
    _add_low_supply_watch(board)
    _add_wait(board)
    _add_output_capacitors(board)


def _add_socket(board: Board) -> None:
    """Without a pull-down on each contact, a USB-C supply never switches its output on."""
    place_on_strip(
        board,
        UsbCReceptacle16Pin,
        Ref.POWER_INPUT,
        purpose="Power input, 5 V at up to 3 A",
        vbus=BoardNet.VBUS,
        ground=BoardNet.GROUND,
        shell=BoardNet.GROUND,
        cc1=BoardNet.USB_CC1,
        cc2=BoardNet.USB_CC2,
    )
    for reference, contact in (
        (Ref.CC1_PULL_DOWN, BoardNet.USB_CC1),
        (Ref.CC2_PULL_DOWN, BoardNet.USB_CC2),
    ):
        place_on_strip(
            board,
            Resistor5Point1Kilohm,
            reference,
            purpose="Tells the supply that a device is connected",
            terminal_a=contact,
            terminal_b=BoardNet.GROUND,
        )


def _add_input_protection(board: Board) -> None:
    """Between the socket and the input switch, against surges and a ringing cable."""
    place_on_strip(
        board,
        UnidirectionalTvs20Volt,
        Ref.INPUT_TVS,
        purpose="Surge clamp of the supply input",
        cathode=BoardNet.VBUS,
        anode=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Capacitor4Point7Microfarad,
        Ref.INPUT_CAPACITOR,
        purpose="Input capacitor",
        terminal_a=BoardNet.VBUS,
        terminal_b=BoardNet.INPUT_DAMPING,
    )
    place_on_strip(
        board,
        Resistor1Ohm1206,
        Ref.INPUT_DAMPING,
        purpose="Damps the ringing of a cable plugged in live",
        terminal_a=BoardNet.INPUT_DAMPING,
        terminal_b=BoardNet.GROUND,
    )


def _add_transistor(board: Board) -> None:
    """The transistor, the parts that turn it on slowly, and the one that turns it off."""
    place_on_strip(
        board,
        InputTransistor,
        Ref.INPUT_SWITCH,
        purpose="Connects the supply with +5V",
        source=BoardNet.VBUS,
        gate=BoardNet.SWITCH_GATE,
        drain=BoardNet.FIVE_VOLTS,
    )
    place_on_strip(
        board,
        PnpTransistor,
        Ref.GATE_CLAMP,
        purpose="Turns the input switch off",
        emitter=BoardNet.VBUS,
        base=BoardNet.SWITCH_BASE,
        collector=BoardNet.SWITCH_GATE,
    )
    place_on_strip(
        board,
        Resistor100Kilohm,
        Ref.CLAMP_RELEASE,
        purpose="Releases the input switch when nothing holds it off",
        terminal_a=BoardNet.VBUS,
        terminal_b=BoardNet.SWITCH_BASE,
    )
    place_on_strip(
        board,
        Resistor100Kilohm,
        Ref.GATE_PULL_DOWN,
        purpose="Turns the input switch on",
        terminal_a=BoardNet.SWITCH_GATE,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Resistor24Kilohm,
        Ref.RAMP_SERIES,
        purpose="Lets the input switch open fast in spite of its ramp",
        terminal_a=BoardNet.SWITCH_GATE,
        terminal_b=BoardNet.SWITCH_RAMP,
    )
    place_on_strip(
        board,
        Capacitor10Nanofarad,
        Ref.RAMP_CAPACITOR,
        purpose="Sets how slowly +5V rises",
        terminal_a=BoardNet.SWITCH_RAMP,
        terminal_b=BoardNet.FIVE_VOLTS,
    )
    place_on_strip(
        board,
        Capacitor3Point3Nanofarad,
        Ref.GATE_HOLD,
        purpose="Holds the gate at the supply while a plug rings",
        terminal_a=BoardNet.VBUS,
        terminal_b=BoardNet.SWITCH_GATE,
    )


def _add_comparators(board: Board) -> None:
    """The two comparators, and the supply that keeps them awake through a short on +5V."""
    place_on_strip(
        board,
        DualComparator,
        Ref.INPUT_COMPARATOR,
        purpose="Compares the supply with its two limits",
        output_1=BoardNet.OVERVOLTAGE_N,
        minus_1=BoardNet.OVERVOLTAGE_SENSE,
        plus_1=BoardNet.REFERENCE,
        ground=BoardNet.GROUND,
        plus_2=BoardNet.LOW_SUPPLY_SENSE,
        minus_2=BoardNet.REFERENCE,
        output_2=BoardNet.SUPPLY_GOOD,
        supply=BoardNet.COMPARATOR_SUPPLY,
    )
    place_on_strip(
        board,
        ShuntReference,
        Ref.INPUT_REFERENCE,
        purpose="Holds 1.24 V for the comparators",
        output=BoardNet.REFERENCE,
        ground=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Resistor10Kilohm,
        Ref.REFERENCE_FEED,
        purpose="Feeds the reference",
        terminal_a=BoardNet.COMPARATOR_SUPPLY,
        terminal_b=BoardNet.REFERENCE,
    )
    place_on_strip(
        board,
        Resistor220Ohm,
        Ref.COMPARATOR_FEED,
        purpose="Spares the diode behind it the rush of a live plug",
        terminal_a=BoardNet.VBUS,
        terminal_b=BoardNet.COMPARATOR_FEED,
    )
    place_on_strip(
        board,
        SignalDiode,
        Ref.COMPARATOR_DIODE,
        purpose="Holds the supply of the comparators when VBUS collapses",
        cathode=BoardNet.COMPARATOR_SUPPLY,
        anode=BoardNet.COMPARATOR_FEED,
    )
    place_on_strip(
        board,
        Capacitor4Point7Microfarad,
        Ref.COMPARATOR_SUPPLY,
        purpose="Holds the supply of the comparators when VBUS collapses",
        terminal_a=BoardNet.COMPARATOR_SUPPLY,
        terminal_b=BoardNet.GROUND,
    )


def _add_overvoltage_watch(board: Board) -> None:
    """Turns the input switch off and starts the wait anew while the supply is too high."""
    place_on_strip(
        board,
        PrecisionResistor18Kilohm,
        Ref.OVERVOLTAGE_TOP,
        purpose="Over-voltage divider, upper resistor",
        terminal_a=BoardNet.VBUS,
        terminal_b=BoardNet.OVERVOLTAGE_SENSE,
    )
    place_on_strip(
        board,
        PrecisionResistor5Point1Kilohm,
        Ref.OVERVOLTAGE_BOTTOM,
        purpose="Over-voltage divider, lower resistor",
        terminal_a=BoardNet.OVERVOLTAGE_SENSE,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Capacitor1Nanofarad,
        Ref.OVERVOLTAGE_FILTER,
        purpose="Keeps short spikes from tripping the input switch",
        terminal_a=BoardNet.OVERVOLTAGE_SENSE,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Resistor10Kilohm,
        Ref.OVERVOLTAGE_DRIVE,
        purpose="Current that turns the input switch off at over-voltage",
        terminal_a=BoardNet.OVERVOLTAGE_N,
        terminal_b=BoardNet.SWITCH_BASE,
    )
    place_on_strip(
        board,
        SignalDiode,
        Ref.OVERVOLTAGE_WAIT_DIODE,
        purpose="Starts the wait anew at over-voltage",
        cathode=BoardNet.OVERVOLTAGE_N,
        anode=BoardNet.LOW_SUPPLY_SENSE,
    )


def _add_rocker(board: Board) -> None:
    """The power switch carries a small current only; its load keeps the contact clean.

    The filter hangs on VBUS instead of ground, so it holds the contact up when the rocker
    jumps, but passes every dip of the supply on at once.
    """
    place_on_strip(
        board,
        Resistor220Ohm,
        Ref.ROCKER_SERIES,
        purpose="Limits the current if the rocker lead is shorted",
        terminal_a=BoardNet.VBUS,
        terminal_b=BoardNet.ROCKER_SUPPLY,
    )
    place_on_strip(
        board,
        RockerHeader2Pin,
        Ref.ROCKER_HEADER,
        purpose="Lead of the power switch",
        supply=BoardNet.ROCKER_SUPPLY,
        enable=BoardNet.ROCKER_ON,
    )
    place_on_strip(
        board,
        Resistor1Kilohm1206,
        Ref.ROCKER_LOAD,
        purpose="Contact load, and pull-down while the rocker is open",
        terminal_a=BoardNet.ROCKER_ON,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Capacitor4Point7Microfarad,
        Ref.ROCKER_FILTER,
        purpose="Rides through a rocker that loses contact for a moment",
        terminal_a=BoardNet.VBUS,
        terminal_b=BoardNet.ROCKER_ON,
    )


def _add_low_supply_watch(board: Board) -> None:
    """Allows +5V only with enough supply behind a closed rocker."""
    place_on_strip(
        board,
        Resistor47Kilohm,
        Ref.LOW_SUPPLY_TOP,
        purpose="Low-supply divider, upper resistor",
        terminal_a=BoardNet.ROCKER_ON,
        terminal_b=BoardNet.LOW_SUPPLY_SENSE,
    )
    place_on_strip(
        board,
        Resistor27Kilohm,
        Ref.LOW_SUPPLY_BOTTOM,
        purpose="Low-supply divider, lower resistor",
        terminal_a=BoardNet.LOW_SUPPLY_SENSE,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Resistor470Kilohm,
        Ref.LOW_SUPPLY_OUTPUT_SHARE,
        purpose="A running board stops at a lower supply than it starts at",
        terminal_a=BoardNet.FIVE_VOLTS,
        terminal_b=BoardNet.LOW_SUPPLY_SENSE,
    )
    place_on_strip(
        board,
        Capacitor10Nanofarad,
        Ref.LOW_SUPPLY_FILTER,
        purpose="Keeps short dips of the supply from opening the input switch",
        terminal_a=BoardNet.LOW_SUPPLY_SENSE,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Capacitor3Point3Nanofarad,
        Ref.LOW_SUPPLY_HOLD,
        purpose="Holds a trip until the wait capacitor is empty",
        terminal_a=BoardNet.SUPPLY_GOOD,
        terminal_b=BoardNet.LOW_SUPPLY_SENSE,
    )


def _add_wait(board: Board) -> None:
    """The input switch stays off until the supply has been good for a while."""
    place_on_strip(
        board,
        Capacitor4Point7Microfarad,
        Ref.WAIT_CAPACITOR,
        purpose="Its charging is the wait before +5V",
        terminal_a=BoardNet.SWITCH_WAIT,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Resistor220Ohm,
        Ref.WAIT_DISCHARGE,
        purpose="Lets the input switch open before the wait capacitor is empty",
        terminal_a=BoardNet.SUPPLY_GOOD,
        terminal_b=BoardNet.SWITCH_WAIT,
    )
    place_on_strip(
        board,
        Resistor47Kilohm,
        Ref.WAIT_DRIVE,
        purpose="Current that holds the input switch off during the wait",
        terminal_a=BoardNet.SUPPLY_GOOD,
        terminal_b=BoardNet.SWITCH_BASE,
    )


def _add_output_capacitors(board: Board) -> None:
    for reference in (
        Ref.FIVE_VOLT_CERAMIC_1,
        Ref.FIVE_VOLT_CERAMIC_2,
        Ref.FIVE_VOLT_CERAMIC_3,
    ):
        place_on_strip(
            board,
            Capacitor10Microfarad,
            reference,
            purpose="Ceramic capacitor of +5V",
            terminal_a=BoardNet.FIVE_VOLTS,
            terminal_b=BoardNet.GROUND,
        )
    place_on_strip(
        board,
        PolarizedCapacitor470Microfarad,
        Ref.FIVE_VOLT_BULK,
        purpose="Bulk capacitor of +5V",
        positive=BoardNet.FIVE_VOLTS,
        negative=BoardNet.GROUND,
    )
