"""The DC input: connector, fuse, surge clamp, eFuse and the 5 V bulk capacitors."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import UNUSED, BoardNet
from pcb.board.placement import place_on_strip
from pcb.components.capacitors.capacitor_1_microfarad import Capacitor1Microfarad
from pcb.components.capacitors.capacitor_1_nanofarad import Capacitor1Nanofarad
from pcb.components.capacitors.capacitor_10_microfarad import Capacitor10Microfarad
from pcb.components.capacitors.capacitor_10_nanofarad import Capacitor10Nanofarad
from pcb.components.capacitors.polarized_capacitor_560_microfarad import (
    PolarizedCapacitor560Microfarad,
)
from pcb.components.connectors.power_connector_4_pin import PowerConnector4Pin
from pcb.components.connectors.test_point import TestPoint
from pcb.components.power.electronic_fuse import ElectronicFuse
from pcb.components.power.fuse_2_ampere import Fuse2Ampere
from pcb.components.resistors.precision_resistor_169_kilohm import (
    PrecisionResistor169Kilohm,
)
from pcb.components.resistors.precision_resistor_604_kilohm import (
    PrecisionResistor604Kilohm,
)
from pcb.components.resistors.resistor_1_65_kilohm import Resistor1Point65Kilohm
from pcb.components.resistors.resistor_1_kilohm import Resistor1Kilohm
from pcb.components.resistors.resistor_261_kilohm import Resistor261Kilohm
from pcb.components.tvs_diodes.bidirectional_tvs_12_volt import BidirectionalTvs12Volt

if TYPE_CHECKING:
    from pcb.board.board import Board


def add_power_entry(board: Board) -> None:
    _add_input(board)
    _add_electronic_fuse(board)
    _add_enable(board)
    _add_rail_capacitance(board)
    _add_test_points(board)


def _add_input(board: Board) -> None:
    """From the jack harness to the eFuse input, clamped against surges."""
    board.power_connector = place_on_strip(
        board,
        PowerConnector4Pin,
        "J4",
        purpose="Power entry: jack and rocker harness",
        dc_input=BoardNet.DC_IN,
        ground=BoardNet.GROUND,
        fused_to_switch=BoardNet.DC_FUSED,
        run=BoardNet.RUN,
    )
    board.input_fuse = place_on_strip(
        board,
        Fuse2Ampere,
        "F1",
        purpose="Input over-current protection on the jack tip",
        unfused_input=BoardNet.DC_IN,
        fused_output=BoardNet.DC_FUSED,
    )
    board.input_tvs = place_on_strip(
        board,
        BidirectionalTvs12Volt,
        "D1",
        purpose="Bidirectional transient suppressor on the eFuse input",
        protected_input=BoardNet.DC_FUSED,
        ground=BoardNet.GROUND,
    )
    board.input_bypass = place_on_strip(
        board,
        Capacitor1Microfarad,
        "C141",
        purpose="eFuse input bypass",
        terminal_a=BoardNet.DC_FUSED,
        terminal_b=BoardNet.GROUND,
    )


def _add_electronic_fuse(board: Board) -> None:
    """The eFuse with the parts that set its limit, ramp, timer and voltage window."""
    board.electronic_fuse = place_on_strip(
        board,
        ElectronicFuse,
        "U74",
        purpose="Input eFuse: inrush, OVLO, reverse blocking, circuit breaker",
        enable_uvlo=BoardNet.EFUSE_EN,
        overvoltage_lockout=BoardNet.EFUSE_OVLO,
        power_good=UNUSED,
        power_good_threshold=BoardNet.EFUSE_OVLO,
        input=BoardNet.DC_FUSED,
        output=BoardNet.FIVE_VOLTS,
        slew_rate=BoardNet.EFUSE_DVDT,
        ground=BoardNet.GROUND,
        current_limit=BoardNet.EFUSE_ILM,
        overcurrent_timer=BoardNet.EFUSE_ITIMER,
    )
    board.current_limit_resistor = place_on_strip(
        board,
        Resistor1Point65Kilohm,
        "R3",
        purpose="eFuse current limit (ILM)",
        terminal_a=BoardNet.EFUSE_ILM,
        terminal_b=BoardNet.GROUND,
    )
    board.slew_capacitor = place_on_strip(
        board,
        Capacitor10Nanofarad,
        "C142",
        purpose="eFuse dVdt",
        terminal_a=BoardNet.EFUSE_DVDT,
        terminal_b=BoardNet.GROUND,
    )
    board.timer_capacitor = place_on_strip(
        board,
        Capacitor1Nanofarad,
        "C143",
        purpose="eFuse ITIMER",
        terminal_a=BoardNet.EFUSE_ITIMER,
        terminal_b=BoardNet.GROUND,
    )
    board.overvoltage_top = place_on_strip(
        board,
        PrecisionResistor604Kilohm,
        "R4",
        purpose="OVLO divider, top",
        terminal_a=BoardNet.EFUSE_OVLO,
        terminal_b=BoardNet.DC_FUSED,
    )
    board.overvoltage_bottom = place_on_strip(
        board,
        PrecisionResistor169Kilohm,
        "R5",
        purpose="OVLO divider, bottom",
        terminal_a=BoardNet.EFUSE_OVLO,
        terminal_b=BoardNet.GROUND,
    )
    board.overvoltage_filter = place_on_strip(
        board,
        Capacitor10Nanofarad,
        "C144",
        purpose="OVLO spike filter",
        terminal_a=BoardNet.EFUSE_OVLO,
        terminal_b=BoardNet.GROUND,
    )


def _add_enable(board: Board) -> None:
    """Hold the eFuse off until the rocker connects RUN."""
    board.enable_top = place_on_strip(
        board,
        PrecisionResistor604Kilohm,
        "R6",
        purpose="EN divider from RUN, top",
        terminal_a=BoardNet.RUN,
        terminal_b=BoardNet.EFUSE_EN,
    )
    board.enable_bottom = place_on_strip(
        board,
        Resistor261Kilohm,
        "R7",
        purpose="EN divider, bottom",
        terminal_a=BoardNet.EFUSE_EN,
        terminal_b=BoardNet.GROUND,
    )
    board.switch_wetting_load = place_on_strip(
        board,
        Resistor1Kilohm,
        "R8",
        purpose="Rocker contact wetting load",
        terminal_a=BoardNet.RUN,
        terminal_b=BoardNet.GROUND,
    )


def _add_rail_capacitance(board: Board) -> None:
    """Bulk and decoupling capacitance behind the eFuse."""
    board.input_bulk_capacitor = place_on_strip(
        board,
        PolarizedCapacitor560Microfarad,
        "C1",
        purpose="LED rail bulk capacitor",
        positive=BoardNet.FIVE_VOLTS,
        negative=BoardNet.GROUND,
    )
    board.host_bulk_capacitor = place_on_strip(
        board,
        PolarizedCapacitor560Microfarad,
        "C140",
        purpose="LED rail bulk capacitor",
        positive=BoardNet.FIVE_VOLTS,
        negative=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Capacitor10Microfarad,
        "C2",
        purpose="Rail decoupling capacitor",
        terminal_a=BoardNet.FIVE_VOLTS,
        terminal_b=BoardNet.GROUND,
    )


def _add_test_points(board: Board) -> None:
    place_on_strip(
        board,
        TestPoint,
        "TP1",
        purpose="5 V test point",
        probe=BoardNet.FIVE_VOLTS,
    )
    place_on_strip(
        board,
        TestPoint,
        "TP2",
        purpose="Ground test point",
        probe=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        TestPoint,
        "TP5",
        purpose="3.3 V test point",
        probe=BoardNet.THREE_VOLTS_THREE,
    )
