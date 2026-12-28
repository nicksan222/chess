"""The USB-C input: socket, surge clamp, eFuse with its settings, and the rocker.

    socket --+-- clamp, capacitors -- eFuse -- +5V, capacitors
             |                          |
             +-- 220 ohm -- rocker -- enable

`docs/power.md` says what each part is for; `board/power` calculates with the same parts.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.placement import place_on_strip
from pcb.components.capacitors.capacitor_1_nanofarad import Capacitor1Nanofarad
from pcb.components.capacitors.capacitor_4_7_microfarad import (
    Capacitor4Point7Microfarad,
)
from pcb.components.capacitors.capacitor_10_microfarad import Capacitor10Microfarad
from pcb.components.capacitors.capacitor_10_nanofarad import Capacitor10Nanofarad
from pcb.components.capacitors.capacitor_100_nanofarad import Capacitor100Nanofarad
from pcb.components.capacitors.polarized_capacitor_470_microfarad import (
    PolarizedCapacitor470Microfarad,
)
from pcb.components.connectors.rocker_header_2_pin import RockerHeader2Pin
from pcb.components.connectors.usb_c_receptacle_16_pin import UsbCReceptacle16Pin
from pcb.components.power.electronic_fuse import ElectronicFuse
from pcb.components.resistors.precision_resistor_13_kilohm import (
    PrecisionResistor13Kilohm,
)
from pcb.components.resistors.precision_resistor_47_kilohm import (
    PrecisionResistor47Kilohm,
)
from pcb.components.resistors.resistor_1_3_kilohm import Resistor1Point3Kilohm
from pcb.components.resistors.resistor_1_kilohm_1206 import Resistor1Kilohm1206
from pcb.components.resistors.resistor_1_ohm_1206 import Resistor1Ohm1206
from pcb.components.resistors.resistor_5_1_kilohm import Resistor5Point1Kilohm
from pcb.components.resistors.resistor_24_kilohm import Resistor24Kilohm
from pcb.components.resistors.resistor_47_kilohm import Resistor47Kilohm
from pcb.components.resistors.resistor_100_kilohm import Resistor100Kilohm
from pcb.components.resistors.resistor_220_ohm import Resistor220Ohm
from pcb.components.tvs_diodes.unidirectional_tvs_20_volt import (
    UnidirectionalTvs20Volt,
)
from pcb.harness import NoConnect
from shared.electronics.references import ComponentReference as Ref

if TYPE_CHECKING:
    from pcb.board.board import Board

AUXILIARY_OPEN = NoConnect("Left open, so the substitute eFuse works here as well")


def add_power_entry(board: Board) -> None:
    _add_socket(board)
    _add_input_protection(board)
    _add_electronic_fuse(board)
    _add_overvoltage_divider(board)
    _add_rocker(board)
    _add_enable_divider(board)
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
    """Between the socket and the eFuse, against surges and a ringing cable."""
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
        purpose="Input capacitor of the eFuse",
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
    place_on_strip(
        board,
        Capacitor100Nanofarad,
        Ref.INPUT_BYPASS,
        purpose="Input bypass of the eFuse",
        terminal_a=BoardNet.VBUS,
        terminal_b=BoardNet.GROUND,
    )


def _add_electronic_fuse(board: Board) -> None:
    """The eFuse, and the parts that set its current limit, ramp and timer."""
    place_on_strip(
        board,
        ElectronicFuse,
        Ref.INPUT_EFUSE,
        purpose="Stops over-voltage and overload, and limits the start-up current",
        enable_uvlo=BoardNet.EFUSE_EN,
        overvoltage_lockout=BoardNet.EFUSE_OVLO,
        auxiliary_off=AUXILIARY_OPEN,
        fault_n=BoardNet.EFUSE_FAULT_N,
        input=BoardNet.VBUS,
        output=BoardNet.FIVE_VOLTS,
        slew_rate=BoardNet.EFUSE_DVDT,
        ground=BoardNet.GROUND,
        current_limit=BoardNet.EFUSE_ILM,
        overcurrent_timer=BoardNet.EFUSE_ITIMER,
    )
    place_on_strip(
        board,
        Resistor1Point3Kilohm,
        Ref.EFUSE_CURRENT_LIMIT,
        purpose="Sets the current limit of the eFuse",
        terminal_a=BoardNet.EFUSE_ILM,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Capacitor10Nanofarad,
        Ref.EFUSE_SLEW_RATE,
        purpose="Sets how slowly +5V rises",
        terminal_a=BoardNet.EFUSE_DVDT,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Capacitor1Nanofarad,
        Ref.EFUSE_OVERLOAD_TIMER,
        purpose="Sets how long an overload may last",
        terminal_a=BoardNet.EFUSE_ITIMER,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Resistor100Kilohm,
        Ref.EFUSE_FAULT_PULL_UP,
        purpose="Pull-up of the eFuse's fault output",
        terminal_a=BoardNet.THREE_VOLTS_THREE,
        terminal_b=BoardNet.EFUSE_FAULT_N,
    )


def _add_overvoltage_divider(board: Board) -> None:
    """Nothing else may join this node: its leakage would move the threshold."""
    place_on_strip(
        board,
        PrecisionResistor47Kilohm,
        Ref.EFUSE_OVERVOLTAGE_TOP,
        purpose="Over-voltage divider, upper resistor",
        terminal_a=BoardNet.VBUS,
        terminal_b=BoardNet.EFUSE_OVLO,
    )
    place_on_strip(
        board,
        PrecisionResistor13Kilohm,
        Ref.EFUSE_OVERVOLTAGE_BOTTOM,
        purpose="Over-voltage divider, lower resistor",
        terminal_a=BoardNet.EFUSE_OVLO,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Capacitor1Nanofarad,
        Ref.EFUSE_OVERVOLTAGE_FILTER,
        purpose="Keeps short spikes from tripping the eFuse",
        terminal_a=BoardNet.EFUSE_OVLO,
        terminal_b=BoardNet.GROUND,
    )


def _add_rocker(board: Board) -> None:
    """The power switch carries a small current only; its load keeps the contact clean."""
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


def _add_enable_divider(board: Board) -> None:
    """Switch the eFuse on only with enough supply behind a closed rocker."""
    place_on_strip(
        board,
        Resistor47Kilohm,
        Ref.EFUSE_ENABLE_TOP,
        purpose="Enable divider, upper resistor",
        terminal_a=BoardNet.ROCKER_ON,
        terminal_b=BoardNet.EFUSE_EN,
    )
    place_on_strip(
        board,
        Resistor24Kilohm,
        Ref.EFUSE_ENABLE_BOTTOM,
        purpose="Enable divider, lower resistor",
        terminal_a=BoardNet.EFUSE_EN,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Capacitor100Nanofarad,
        Ref.EFUSE_ENABLE_FILTER,
        purpose="Rides through a bouncing rocker",
        terminal_a=BoardNet.EFUSE_EN,
        terminal_b=BoardNet.GROUND,
    )


def _add_output_capacitors(board: Board) -> None:
    for reference in (Ref.EFUSE_OUTPUT_1, Ref.EFUSE_OUTPUT_2, Ref.EFUSE_OUTPUT_3):
        place_on_strip(
            board,
            Capacitor10Microfarad,
            reference,
            purpose="Output capacitor of the eFuse",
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
