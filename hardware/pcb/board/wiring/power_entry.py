"""Copper of the USB-C input, the eFuse with its settings, and the rocker.

Seen from above, with the board's front edge at the bottom:

    ROCKER_ON  -------------------- enable divider and filter    fault pull-up -- pad
    overvoltage divider, filter  | timer | current limit | slew rate
    input capacitors             |     eFuse     |        output capacitors
    damping resistor          surge clamp
    CC2 resistor ----------- USB-C socket ------------ CC1 resistor

Supply copper is in `planes.py`: VBUS on both sides below the clamp, +5V on top beside the
output. The settings leave the eFuse through its own vias and pass its supply copper on
the underside, those of the input to the left and those of the output to the right.
"""

from __future__ import annotations

from itertools import pairwise
from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.wiring.copper import (
    BOTTOM,
    POWER_COPPER,
    TOP,
    Position,
    StripPad,
    StripPads,
    by_column,
    joined,
    track,
    via,
)
from pcb.harness import RouteStage
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.usb_c_receptacle import UsbCReceptaclePin

if TYPE_CHECKING:
    from pcb.board.board import Board

GROUND, VBUS = BoardNet.GROUND, BoardNet.VBUS

OVERVOLTAGE_PARTS = (
    Ref.EFUSE_OVERVOLTAGE_TOP,
    Ref.EFUSE_OVERVOLTAGE_BOTTOM,
    Ref.EFUSE_OVERVOLTAGE_FILTER,
)
ENABLE_PARTS = (
    Ref.EFUSE_ENABLE_TOP,
    Ref.EFUSE_ENABLE_BOTTOM,
    Ref.EFUSE_ENABLE_FILTER,
)
OUTPUT_SETTING_PARTS = (
    Ref.EFUSE_OVERLOAD_TIMER,
    Ref.EFUSE_CURRENT_LIMIT,
    Ref.EFUSE_SLEW_RATE,
)
POWER_CAPACITORS = (
    Ref.INPUT_BYPASS,
    Ref.EFUSE_OUTPUT_1,
    Ref.EFUSE_OUTPUT_2,
    Ref.EFUSE_OUTPUT_3,
)
# The supply pads of these parts get their copper here instead of an automatic via.
HAND_WIRED_PARTS = (
    Ref.INPUT_TVS,
    Ref.INPUT_CAPACITOR,
    Ref.INPUT_DAMPING,
    *POWER_CAPACITORS,
    *OVERVOLTAGE_PARTS,
    *OUTPUT_SETTING_PARTS,
)
# How far a ground via stands from the middle of the pad of such a capacitor.
CAPACITOR_VIA_MM = 1.25
# The resistor of the input capacitor carries up to 25 A when a cable is plugged in live.
# That takes only some microseconds and warms even a thin track by less than 1 C, so this
# width is a reserve. The ground vias stand in front of the resistor's pad.
DAMPING_COPPER_MM = 1.2
DAMPING_VIAS_X_MM, DAMPING_VIA_DOWN_MM = (-82.5, -81.3), 1.3

# --- USB-C -------------------------------------------------------------------
# The CC lines change sides here, in front of the clamp and clear of the VBUS copper. The
# name of the socket is printed between them.
CC_VIAS = {BoardNet.USB_CC1: (-73.7, -231.4), BoardNet.USB_CC2: (-76.3, -231.4)}
# As wide as the land of a VBUS contact, up into the pour behind the socket.
VBUS_CONTACT_COPPER_MM, VBUS_JOIN_Y_MM = 0.6, -231.0
# VBUS changes sides in two groups, so that both sides carry it on either side of the clamp.
VBUS_VIAS = (
    *((x, -230.0) for x in (-78.6, -77.5, -76.4)),
    *((-79.4, y) for y in (-228.6, -227.4, -226.2)),
    *((x, -225.0) for x in (-78.6, -77.5)),
)
# The surge of the clamp goes straight into both ground planes.
CLAMP_COPPER_MM = 2.0
CLAMP_VIAS = tuple((x, y) for x in (-70.8, -69.6) for y in (-228.6, -227.5, -226.4))

# --- eFuse settings ----------------------------------------------------------
# Columns between the parts of the row behind the eFuse, clear of their pads.
OVERVOLTAGE_X_MM, TIMER_X_MM, LIMIT_X_MM, SLEW_RATE_X_MM = -77.4, -75.0, -70.2, -67.9
# Lines of the input side on their way below the row, from the left.
ENABLE_LANE_X_MM, FAULT_LANE_X_MM = -76.7, -76.1
# Lines of the output side: the timer passes the eFuse's output vias on the left, the
# others on the right.
TIMER_TURN_X_MM, SLEW_RATE_TURN_X_MM = -74.2, -70.9
LIMIT_LANE_X_MM, SLEW_RATE_LANE_X_MM = -70.0, -69.0

# --- Rocker ------------------------------------------------------------------
# Behind the bulk capacitor, whose leads come through the board.
ROCKER_ON_LANE_Y_MM = -210.0


def power_entry_copper(board: Board) -> RouteStage:
    pads = StripPads(board)
    return joined(
        (
            _usb_contacts(pads),
            _supply_input(pads),
            _capacitor_grounds(pads),
            _input_damping(pads),
            _input_settings(pads),
            _output_settings(pads),
            _rocker(pads),
        )
    )


def _usb_contacts(pads: StripPads) -> RouteStage:
    """Each CC contact dives between the VBUS lands and goes round on top."""
    lines: list[RouteStage] = []
    for net, pin, resistor in (
        (BoardNet.USB_CC1, UsbCReceptaclePin.CC1, Ref.CC1_PULL_DOWN),
        (BoardNet.USB_CC2, UsbCReceptaclePin.CC2, Ref.CC2_PULL_DOWN),
    ):
        contact, dive = pads.pin(Ref.POWER_INPUT, pin), CC_VIAS[net]
        end = pads.on(resistor, net)
        paths = (
            track(net, BOTTOM, *by_column(contact.at, contact.x, dive)),
            track(net, TOP, dive, (end.x, dive[1]), end),
        )
        lines.append(RouteStage(paths, (via(net, dive),)))
    return joined(lines)


def _supply_input(pads: StripPads) -> RouteStage:
    """One wide path from the vias over the clamp to the eFuse: no surge gets past it."""
    contacts = [
        pads.pin(Ref.POWER_INPUT, pin)
        for pin in (UsbCReceptaclePin.VBUS_A4, UsbCReceptaclePin.VBUS_B4)
    ]
    clamp, ground = pads.on(Ref.INPUT_TVS, VBUS), pads.on(Ref.INPUT_TVS, GROUND)
    _, efuse_y = pads.port(Ref.INPUT_EFUSE, "input_south")
    over_the_clamp = ((clamp.x, VBUS_VIAS[0][1]), clamp, (clamp.x, efuse_y))
    to_the_planes = (ground, (CLAMP_VIAS[-1][0], ground.y))
    return RouteStage(
        paths=(
            track(VBUS, TOP, *over_the_clamp, width_mm=CLAMP_COPPER_MM),
            track(GROUND, TOP, *to_the_planes, width_mm=CLAMP_COPPER_MM),
            *(
                track(
                    VBUS,
                    BOTTOM,
                    contact,
                    (contact.x, VBUS_JOIN_Y_MM),
                    width_mm=VBUS_CONTACT_COPPER_MM,
                )
                for contact in contacts
            ),
        ),
        vias=(
            *(via(VBUS, at, POWER_COPPER) for at in VBUS_VIAS),
            *(via(GROUND, at, POWER_COPPER) for at in CLAMP_VIAS),
        ),
    )


def _capacitor_grounds(pads: StripPads) -> RouteStage:
    """The supply copper surrounds these pads, so their vias stand in front of them."""
    grounds = [pads.on(reference, GROUND) for reference in POWER_CAPACITORS]
    vias = [(pad.x, pad.y - CAPACITOR_VIA_MM) for pad in grounds]
    return RouteStage(
        paths=tuple(
            track(GROUND, TOP, pad, at, size=POWER_COPPER)
            for pad, at in zip(grounds, vias, strict=True)
        ),
        vias=tuple(via(GROUND, at, POWER_COPPER) for at in vias),
    )


def _input_damping(pads: StripPads) -> RouteStage:
    """From the input capacitor straight into its resistor, and from there to ground."""
    middle, ground = BoardNet.INPUT_DAMPING, pads.on(Ref.INPUT_DAMPING, GROUND)
    vias = [(x, ground.y - DAMPING_VIA_DOWN_MM) for x in DAMPING_VIAS_X_MM]
    return RouteStage(
        paths=(
            track(
                middle,
                TOP,
                pads.on(Ref.INPUT_CAPACITOR, middle),
                pads.on(Ref.INPUT_DAMPING, middle),
                width_mm=DAMPING_COPPER_MM,
            ),
            track(GROUND, TOP, ground, *vias, size=POWER_COPPER),
        ),
        vias=tuple(via(GROUND, at, POWER_COPPER) for at in vias),
    )


def _input_settings(pads: StripPads) -> RouteStage:
    """Over-voltage divider, enable divider and fault output."""
    overvoltage, enable = BoardNet.EFUSE_OVLO, BoardNet.EFUSE_EN
    fault = BoardNet.EFUSE_FAULT_N
    upper, lower, spikes = (pads.on(part, overvoltage) for part in OVERVOLTAGE_PARTS)
    upper_enable, lower_enable, bounce = (
        pads.on(part, enable) for part in ENABLE_PARTS
    )
    pull_up, test_pad = pads.on(Ref.EFUSE_FAULT_PULL_UP, fault), pads.probe(fault)
    overvoltage_port = pads.port(Ref.INPUT_EFUSE, "overvoltage")

    overvoltage_rise = (OVERVOLTAGE_X_MM, lower.y)
    enable_rise = (OVERVOLTAGE_X_MM, lower_enable.y)
    fault_rise = (TIMER_X_MM, pull_up.y)
    before_test_pad = (test_pad.x - (test_pad.y - pull_up.y), pull_up.y)
    supply, source = (
        pads.on(part, VBUS) for part in (OVERVOLTAGE_PARTS[0], Ref.INPUT_CAPACITOR)
    )
    ground, ground_right = (pads.on(part, GROUND) for part in OVERVOLTAGE_PARTS[1:])
    ground_via = (OVERVOLTAGE_X_MM, ground.y)
    return joined(
        (
            _setting(
                overvoltage,
                by_column(overvoltage_port, overvoltage_port[0], overvoltage_rise),
                (upper, lower, overvoltage_rise, spikes),
            ),
            _setting(
                enable,
                by_column(
                    pads.port(Ref.INPUT_EFUSE, "enable"), ENABLE_LANE_X_MM, enable_rise
                ),
                (upper_enable, lower_enable, enable_rise, bounce),
            ),
            _setting(
                fault,
                by_column(
                    pads.port(Ref.INPUT_EFUSE, "fault"), FAULT_LANE_X_MM, fault_rise
                ),
                (fault_rise, pull_up, before_test_pad, test_pad),
            ),
            RouteStage(
                paths=(
                    track(VBUS, TOP, source, (source.x, supply.y), supply),
                    track(GROUND, TOP, ground, ground_via, ground_right),
                ),
                vias=(via(GROUND, ground_via),),
            ),
        )
    )


def _output_settings(pads: StripPads) -> RouteStage:
    """Timer, current limit and slew rate, the limit by the shortest way."""
    timer_net, limit_net = BoardNet.EFUSE_ITIMER, BoardNet.EFUSE_ILM
    slew_net = BoardNet.EFUSE_DVDT
    timer = pads.on(Ref.EFUSE_OVERLOAD_TIMER, timer_net)
    limit = pads.on(Ref.EFUSE_CURRENT_LIMIT, limit_net)
    slew = pads.on(Ref.EFUSE_SLEW_RATE, slew_net)
    timer_port, limit_port, slew_port = (
        pads.port(Ref.INPUT_EFUSE, name)
        for name in ("timer", "current_limit", "slew_rate")
    )
    timer_rise, limit_rise = (TIMER_X_MM, timer.y), (LIMIT_X_MM, limit.y)
    slew_rise = (SLEW_RATE_X_MM, slew.y)
    timer_turn = (TIMER_TURN_X_MM, timer_port[1])
    slew_turn = (SLEW_RATE_TURN_X_MM, slew_port[1])
    grounds = tuple(pads.on(part, GROUND) for part in OUTPUT_SETTING_PARTS)
    ground_vias = tuple(
        ((left.x + right.x) / 2, left.y) for left, right in pairwise(grounds)
    )
    return joined(
        (
            _setting(
                timer_net,
                (timer_port, *by_column(timer_turn, TIMER_X_MM, timer_rise)),
                (timer_rise, timer),
            ),
            _setting(
                limit_net,
                by_column(limit_port, LIMIT_LANE_X_MM, limit_rise),
                (limit_rise, limit),
            ),
            _setting(
                slew_net,
                (slew_port, *by_column(slew_turn, SLEW_RATE_LANE_X_MM, slew_rise)),
                (slew_rise, slew),
            ),
            RouteStage(
                paths=tuple(
                    track(GROUND, TOP, left, at, right)
                    for (left, right), at in zip(
                        pairwise(grounds), ground_vias, strict=True
                    )
                ),
                vias=tuple(via(GROUND, at) for at in ground_vias),
            ),
        )
    )


def _setting(
    net: BoardNet,
    below: tuple[Position, ...],
    on_top: tuple[Position | StripPad, ...],
) -> RouteStage:
    """From the eFuse's own via on the underside, then up and along the parts of the net."""
    return RouteStage(
        paths=(track(net, BOTTOM, *below), track(net, TOP, *on_top)),
        vias=(via(net, below[-1]),),
    )


def _rocker(pads: StripPads) -> RouteStage:
    """Supply through the series resistor to the switch, and back to the enable divider."""
    on, supply = BoardNet.ROCKER_ON, BoardNet.ROCKER_SUPPLY
    lead, lead_back = pads.on(Ref.ROCKER_HEADER, supply), pads.on(Ref.ROCKER_HEADER, on)
    series, load = pads.on(Ref.ROCKER_SERIES, supply), pads.on(Ref.ROCKER_LOAD, on)
    series_input, source = (
        pads.on(part, VBUS) for part in (Ref.ROCKER_SERIES, Ref.INPUT_CAPACITOR)
    )
    divider = pads.on(Ref.EFUSE_ENABLE_TOP, on)
    probe_on, probe_supply = pads.probe(on), pads.probe(supply)
    probe_input = pads.probe(VBUS)
    lane = ROCKER_ON_LANE_Y_MM
    tap = (series_input.x, source.y)
    return RouteStage(
        (
            track(VBUS, TOP, source, tap, series_input),
            track(VBUS, TOP, tap, (tap[0], probe_input.y), probe_input),
            track(supply, TOP, series, (lead.x, series.y), lead),
            track(
                supply,
                TOP,
                (lead.x, series.y),
                (lead.x, probe_supply.y),
                probe_supply,
            ),
            track(on, TOP, lead_back, (lead_back.x, lane), (divider.x, lane), divider),
            track(on, TOP, (load.x, lane), load),
            track(on, TOP, lead_back, (probe_on.x, lead_back.y), probe_on),
        )
    )
