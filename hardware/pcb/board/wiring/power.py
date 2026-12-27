"""Copper of the power entry: the input path and the eFuse with its settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.layout import standard_via
from pcb.board.nets import BoardNet
from pcb.harness import Bend, CopperLayer, CopperPath, NetRoute, Point, RouteStage
from pcb.harness.components.capacitor import CapacitorPin
from pcb.harness.components.resistor import ResistorPin
from shared.electronics import FusePin, PowerHeaderPin
from shared.electronics.efuse import EfusePin
from shared.electronics.passives import TvsDiodePin

if TYPE_CHECKING:
    from pcb.board.board import Board

INPUT_WIDTH_MM = 1.5
CLAMP_WIDTH_MM = 1.0
SETTING_WIDTH_MM = 0.31
# For the eFuse pins that sit too close together for a wider track.
FINE_PITCH_WIDTH_MM = 0.2


def fanout_exclusions(board: Board) -> tuple[str, ...]:
    """Parts whose ground pads are joined below instead of by one via each."""
    return tuple(
        part.reference
        for part in (
            board.current_limit_resistor,
            board.slew_capacitor,
            board.timer_capacitor,
            board.overvoltage_filter,
        )
    )


def power_copper(board: Board) -> RouteStage:
    """Connect the eFuse's package ports to the parts around it."""
    fuse = board.electronic_fuse
    shared_ground = fuse.local_point(4.5, -2.2)
    timer_ground = fuse.local_point(5.45, 2.4)
    ground = fuse.net(EfusePin.GROUND)
    overvoltage = fuse.net(EfusePin.OVERVOLTAGE_LOCKOUT)
    junction = _overvoltage_junction(board)
    return RouteStage(
        paths=(
            *_harness_paths(board),
            *_input_spine(board),
            *_setting_paths(board),
            *_ground_paths(board, shared_ground, timer_ground),
            CopperPath(
                overvoltage,
                (
                    fuse.port("overvoltage"),
                    junction,
                    board.overvoltage_top.endpoint(ResistorPin.TERMINAL_A),
                ),
            ),
            *_input_branches(board),
        ),
        vias=(
            standard_via(ground, shared_ground),
            standard_via(ground, timer_ground),
            standard_via(overvoltage, junction),
        ),
    )


def _harness_paths(board: Board) -> tuple[CopperPath, ...]:
    """The jack's supply crosses the fuse on its way back to the rocker."""
    connector, fuse = board.power_connector, board.input_fuse
    return tuple(
        CopperPath(
            net,
            (connector.endpoint(connector_pin), fuse.endpoint(fuse_pin)),
            width_mm=INPUT_WIDTH_MM,
            bend=Bend.VERTICAL_FIRST,
        )
        for net, connector_pin, fuse_pin in (
            (BoardNet.DC_IN, PowerHeaderPin.DC_INPUT, FusePin.UNFUSED_INPUT),
            (BoardNet.DC_FUSED, PowerHeaderPin.FUSED_TO_SWITCH, FusePin.FUSED_OUTPUT),
        )
    )


def _input_spine(board: Board) -> tuple[CopperPath, ...]:
    """Join both input ports of the eFuse to the column of the connector pin."""
    fuse = board.electronic_fuse
    net = fuse.net(EfusePin.INPUT)
    north, south = fuse.port("input_north"), fuse.port("input_south")
    connector = board.power_connector.pin_position(PowerHeaderPin.FUSED_TO_SWITCH)
    return tuple(
        CopperPath(net, (start, Point(connector.x_mm, y)), width_mm=INPUT_WIDTH_MM)
        for start, y in (
            (north, north.y_mm),
            (south, south.y_mm),
            (connector, north.y_mm),
        )
    )


def _setting_paths(board: Board) -> tuple[CopperPath, ...]:
    """Join each setting port of the eFuse to its own part."""
    fuse = board.electronic_fuse
    limit = board.current_limit_resistor
    return tuple(
        CopperPath(fuse.net(pin), (fuse.port(port), endpoint), width_mm=width)
        for pin, port, endpoint, width in (
            (
                EfusePin.OVERCURRENT_TIMER,
                "timer",
                board.timer_capacitor.endpoint(CapacitorPin.TERMINAL_A),
                SETTING_WIDTH_MM,
            ),
            (
                EfusePin.CURRENT_LIMIT,
                "current_limit",
                limit.endpoint(ResistorPin.TERMINAL_A),
                FINE_PITCH_WIDTH_MM,
            ),
            (
                EfusePin.GROUND,
                "ground",
                limit.endpoint(ResistorPin.TERMINAL_B),
                FINE_PITCH_WIDTH_MM,
            ),
            (
                EfusePin.SLEW_RATE,
                "slew_rate",
                board.slew_capacitor.endpoint(CapacitorPin.TERMINAL_A),
                SETTING_WIDTH_MM,
            ),
        )
    )


def _ground_paths(
    board: Board, shared_ground: Point, timer_ground: Point
) -> tuple[CopperPath, ...]:
    """Gather the ground pads of the setting parts at two vias."""
    ground = board.electronic_fuse.net(EfusePin.GROUND)
    slew = board.slew_capacitor.endpoint(CapacitorPin.TERMINAL_B)
    return tuple(
        CopperPath(ground, points)
        for points in (
            (
                board.current_limit_resistor.endpoint(ResistorPin.TERMINAL_B),
                slew,
                shared_ground,
            ),
            (board.timer_capacitor.endpoint(CapacitorPin.TERMINAL_B), timer_ground),
            (board.overvoltage_filter.endpoint(CapacitorPin.TERMINAL_B), slew),
        )
    )


def _input_branches(board: Board) -> tuple[CopperPath, ...]:
    """Drop the divider, the bypass capacitor and the surge clamp onto the spine."""
    fuse = board.electronic_fuse
    net = fuse.net(EfusePin.INPUT)
    divider, bypass, clamp = board.overvoltage_top, board.input_bypass, board.input_tvs
    divider_pad = divider.pin_position(ResistorPin.TERMINAL_B)
    bypass_pad = bypass.pin_position(CapacitorPin.TERMINAL_A)
    clamp_pad = clamp.pin_position(TvsDiodePin.PROTECTED_INPUT)
    connector = board.power_connector.pin_position(PowerHeaderPin.FUSED_TO_SWITCH)
    return (
        CopperPath(
            net,
            (
                divider.endpoint(ResistorPin.TERMINAL_B),
                Point(divider_pad.x_mm, fuse.port("input_south").y_mm),
            ),
        ),
        CopperPath(
            net,
            (
                bypass.endpoint(CapacitorPin.TERMINAL_A),
                Point(bypass_pad.x_mm, fuse.port("input_north").y_mm),
            ),
        ),
        CopperPath(
            net,
            (
                clamp.endpoint(TvsDiodePin.PROTECTED_INPUT),
                Point(connector.x_mm, clamp_pad.y_mm),
            ),
            width_mm=CLAMP_WIDTH_MM,
        ),
    )


def _overvoltage_junction(board: Board) -> Point:
    """The via halfway between the eFuse port and the divider's top resistor."""
    port = board.electronic_fuse.port("overvoltage")
    pad = board.overvoltage_top.pin_position(ResistorPin.TERMINAL_A)
    return Point((port.x_mm + pad.x_mm) / 2, (port.y_mm + pad.y_mm) / 2)


def bias_copper(board: Board) -> RouteStage:
    """Resume bias routes from package ports, sharing nearby ground and filter paths."""
    top, bottom = board.overvoltage_top, board.overvoltage_bottom
    overvoltage = bottom.net(ResistorPin.TERMINAL_A)
    bottom_pad = bottom.pin_position(ResistorPin.TERMINAL_A)
    bottom_escape = Point(bottom_pad.x_mm, bottom_pad.y_mm + 1.3)
    fuse, connector = board.electronic_fuse, board.power_connector
    wetting_load = board.switch_wetting_load.endpoint(ResistorPin.TERMINAL_A)
    overvoltage_filter = board.overvoltage_filter.endpoint(CapacitorPin.TERMINAL_A)
    return RouteStage(
        paths=(
            CopperPath(
                overvoltage, (bottom.endpoint(ResistorPin.TERMINAL_A), bottom_escape)
            ),
            CopperPath(
                board.enable_top.net(ResistorPin.TERMINAL_A),
                (board.enable_top.endpoint(ResistorPin.TERMINAL_A), wetting_load),
            ),
            CopperPath(
                overvoltage,
                (bottom.endpoint(ResistorPin.TERMINAL_A), overvoltage_filter),
            ),
        ),
        vias=(standard_via(overvoltage, bottom_escape),),
        nets=(
            NetRoute(
                fuse.net(EfusePin.ENABLE_UVLO),
                preferred_layer=CopperLayer.BOTTOM,
                reserve_group=True,
                via_keepout_mm=1.2,
                escapes=((fuse.endpoint(EfusePin.ENABLE_UVLO), fuse.port("enable")),),
            ),
            NetRoute(
                fuse.net(EfusePin.OVERVOLTAGE_LOCKOUT),
                preferred_layer=CopperLayer.BOTTOM,
                reserve_group=True,
                via_keepout_mm=1.2,
                omit=(
                    fuse.endpoint(EfusePin.OVERVOLTAGE_LOCKOUT),
                    fuse.endpoint(EfusePin.POWER_GOOD_THRESHOLD),
                    overvoltage_filter,
                ),
                escapes=(
                    (
                        top.endpoint(ResistorPin.TERMINAL_A),
                        _overvoltage_junction(board),
                    ),
                    (bottom.endpoint(ResistorPin.TERMINAL_A), bottom_escape),
                ),
            ),
            NetRoute(
                connector.net(PowerHeaderPin.RUN),
                preferred_layer=CopperLayer.BOTTOM,
                reserve_group=True,
                via_keepout_mm=1.2,
                last_reference=connector.reference,
                omit=(wetting_load,),
            ),
        ),
    )
