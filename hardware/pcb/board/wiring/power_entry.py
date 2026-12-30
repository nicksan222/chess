"""Copper of the USB-C input, the input switch with its two watchers, and the rocker.

Seen from above, with the board's front edge at the bottom:

    ROCKER_ON ---- low-supply divider                  bulk     output capacitors ---- pads
    reference   comparators   over-voltage divider   capacitor       transistor
    wait        diodes        base resistors         damping    surge clamp     gate parts
                                                  CC2 resistor -- socket -- CC1 resistor

Supply copper is in `planes.py`: VBUS on both sides below the clamp and on top as far as the
transistor's sources, +5V on top from its drains on. The slow lines of the comparators
cross each other on the underside, as does the VBUS that they and the rocker live on.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.wiring.copper import (
    BOTTOM,
    POWER_COPPER,
    TOP,
    StripPads,
    by_column,
    joined,
    track,
    via,
)
from pcb.harness import RouteStage
from shared.electronics.dual_comparator import DualComparatorPin
from shared.electronics.input_transistor import InputTransistorPin
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.shunt_reference import ShuntReferencePin
from shared.electronics.usb_c_receptacle import UsbCReceptaclePin

if TYPE_CHECKING:
    from pcb.board.board import Board

GROUND, VBUS, FIVE_VOLTS = BoardNet.GROUND, BoardNet.VBUS, BoardNet.FIVE_VOLTS

OUTPUT_CAPACITORS = (
    Ref.FIVE_VOLT_CERAMIC_1,
    Ref.FIVE_VOLT_CERAMIC_2,
    Ref.FIVE_VOLT_CERAMIC_3,
)
# The supply pads of these parts get their copper here instead of an automatic via.
HAND_WIRED_PARTS = (
    Ref.INPUT_TVS,
    Ref.INPUT_CAPACITOR,
    Ref.INPUT_DAMPING,
    Ref.INPUT_SWITCH,
    Ref.RAMP_CAPACITOR,
    Ref.GATE_HOLD,
    *OUTPUT_CAPACITORS,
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

# --- Transistor --------------------------------------------------------------
# +5V goes down to its plane between the drains and the capacitors.
FIVE_VOLT_VIAS = tuple((-80.0 + 1.1 * step, -214.2) for step in range(8))
# Behind the clamp, to the emitter of the transistor that holds the gate.
EMITTER_LANE_Y_MM, EMITTER_COPPER_MM = -224.6, 0.5
# The gate line passes the ramp capacitor in front and the +5V pad on the right.
GATE_LANE_Y_MM, GATE_PASS_Y_MM, GATE_COLUMN_X_MM = -220.6, -221.7, -59.6
RAMP_COLUMN_X_MM = -64.9
# Inside the +5V pour behind the drains.
DRAIN_POUR_Y_MM = -216.5

# --- Comparators -------------------------------------------------------------
# The base line runs on the underside, behind the VBUS copper below the clamp.
BASE_VIA_DOWN_MM, BASE_RISE = 1.0, (-85.6, -225.2)
# VBUS for the comparators and the rocker, in front of their parts.
VBUS_LANE_Y_MM = -231.2
# The low-supply node goes round the comparators below them, to its diode in front.
SENSE_COLUMN_X_MM, SENSE_DIVE_Y_MM, SENSE_RISE_Y_MM = -93.75, -217.6, -224.6
# The output beside it leaves between the two rows of pins of the comparators.
GOOD_LANE_Y_MM, GOOD_DIVE_X_MM, GOOD_RISE_X_MM = -221.5, -92.4, -89.4

# --- Rocker ------------------------------------------------------------------
# Behind the bulk capacitor, whose leads come through the board.
ROCKER_ON_LANE_Y_MM = -210.0


def power_entry_copper(board: Board) -> RouteStage:
    pads = StripPads(board)
    return joined(
        (
            _usb_contacts(pads),
            _supply_input(pads),
            _supply_output(pads),
            _input_damping(pads),
            _gate(pads),
            _base(pads),
            _comparator_supply(pads),
            _reference(pads),
            _overvoltage(pads),
            _low_supply(pads),
            _supply_good(pads),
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
    """One wide path from the vias over the clamp to the transistor: no surge gets past it."""
    contacts = [
        pads.pin(Ref.POWER_INPUT, pin)
        for pin in (UsbCReceptaclePin.VBUS_A4, UsbCReceptaclePin.VBUS_B4)
    ]
    clamp, ground = pads.on(Ref.INPUT_TVS, VBUS), pads.on(Ref.INPUT_TVS, GROUND)
    source = pads.pin(Ref.INPUT_SWITCH, InputTransistorPin.SOURCE_2)
    over_the_clamp = ((clamp.x, VBUS_VIAS[0][1]), clamp, (clamp.x, source.y))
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


def _supply_output(pads: StripPads) -> RouteStage:
    """From the drains past the capacitors into the plane; the pour joins them all."""
    grounds = [pads.on(reference, GROUND) for reference in OUTPUT_CAPACITORS]
    behind = [(pad.x, pad.y + CAPACITOR_VIA_MM) for pad in grounds]
    return RouteStage(
        paths=tuple(
            track(GROUND, TOP, pad, at, size=POWER_COPPER)
            for pad, at in zip(grounds, behind, strict=True)
        ),
        vias=(
            *(via(GROUND, at, POWER_COPPER) for at in behind),
            *(via(FIVE_VOLTS, at, POWER_COPPER) for at in FIVE_VOLT_VIAS),
        ),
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


def _gate(pads: StripPads) -> RouteStage:
    """Along the parts that move the gate, and round them to its test pad."""
    gate, ramp = BoardNet.SWITCH_GATE, BoardNet.SWITCH_RAMP
    pin, clamp = pads.on(Ref.INPUT_SWITCH, gate), pads.on(Ref.GATE_CLAMP, gate)
    pull_down, series = (
        pads.on(part, gate) for part in (Ref.GATE_PULL_DOWN, Ref.RAMP_SERIES)
    )
    probe = pads.probe(gate)
    slow, capacitor = pads.on(Ref.RAMP_SERIES, ramp), pads.on(Ref.RAMP_CAPACITOR, ramp)
    output = pads.on(Ref.RAMP_CAPACITOR, FIVE_VOLTS)
    hold = pads.on(Ref.GATE_HOLD, gate)
    lane, front = GATE_LANE_Y_MM, GATE_PASS_Y_MM
    column, ramp_column = GATE_COLUMN_X_MM, RAMP_COLUMN_X_MM
    return RouteStage(
        paths=(
            track(gate, TOP, pin, (pin.x, lane), clamp, pull_down, series),
            track(
                gate,
                TOP,
                series,
                (series.x, front),
                (column, front),
                (column, probe.y),
                probe,
            ),
            track(gate, TOP, hold, (hold.x, front), (series.x, front)),
            track(
                ramp,
                TOP,
                slow,
                (ramp_column, slow.y),
                (ramp_column, capacitor.y),
                capacitor,
            ),
            track(
                FIVE_VOLTS, TOP, output, (output.x, DRAIN_POUR_Y_MM), size=POWER_COPPER
            ),
        )
    )


def _base(pads: StripPads) -> RouteStage:
    """The transistor that holds the gate: its emitter and the three resistors of its base."""
    net = BoardNet.SWITCH_BASE
    emitter, base = pads.on(Ref.GATE_CLAMP, VBUS), pads.on(Ref.GATE_CLAMP, net)
    release, high, wait = (
        pads.on(part, net)
        for part in (Ref.CLAMP_RELEASE, Ref.OVERVOLTAGE_DRIVE, Ref.WAIT_DRIVE)
    )
    dive = (base.x, base.y - BASE_VIA_DOWN_MM)
    source = pads.pin(Ref.INPUT_SWITCH, InputTransistorPin.SOURCE_3)
    return RouteStage(
        paths=(
            track(
                VBUS,
                TOP,
                emitter,
                (emitter.x, EMITTER_LANE_Y_MM),
                (source.x, EMITTER_LANE_Y_MM),
                width_mm=EMITTER_COPPER_MM,
            ),
            track(
                VBUS,
                TOP,
                emitter,
                pads.on(Ref.GATE_HOLD, VBUS),
                width_mm=EMITTER_COPPER_MM,
            ),
            track(net, TOP, base, dive),
            track(net, BOTTOM, dive, (BASE_RISE[0], dive[1]), BASE_RISE),
            track(net, TOP, BASE_RISE, (high.x, BASE_RISE[1])),
            track(net, TOP, release, high, wait),
        ),
        vias=(via(net, dive), via(net, BASE_RISE)),
    )


def _comparator_supply(pads: StripPads) -> RouteStage:
    """VBUS below everything, then through the resistor and the diode to the capacitor."""
    feed, held = BoardNet.COMPARATOR_FEED, BoardNet.COMPARATOR_SUPPLY
    lane = VBUS_LANE_Y_MM
    series, rocker = (
        pads.on(part, VBUS) for part in (Ref.COMPARATOR_FEED, Ref.ROCKER_SERIES)
    )
    probe, start = pads.probe(VBUS), VBUS_VIAS[0]
    fed, anode = pads.on(Ref.COMPARATOR_FEED, feed), pads.on(Ref.COMPARATOR_DIODE, feed)
    cathode = pads.on(Ref.COMPARATOR_DIODE, held)
    capacitor = pads.on(Ref.COMPARATOR_SUPPLY, held)
    pin = pads.pin(Ref.INPUT_COMPARATOR, DualComparatorPin.SUPPLY)
    reference_feed = pads.on(Ref.REFERENCE_FEED, held)
    rises = [(part.x, lane) for part in (series, rocker)]
    turn = (start[0] + (lane - start[1]), lane)
    return RouteStage(
        paths=(
            track(VBUS, BOTTOM, start, turn, *rises, size=POWER_COPPER),
            track(VBUS, TOP, rises[0], series),
            track(VBUS, TOP, rises[1], rocker),
            track(VBUS, TOP, (rocker.x, probe.y), probe),
            track(feed, TOP, fed, (anode.x + (anode.y - fed.y), fed.y), anode),
            track(held, TOP, pin, (cathode.x, pin.y), cathode),
            track(
                held, TOP, reference_feed, (reference_feed.x, pin.y), (cathode.x, pin.y)
            ),
            track(
                held,
                TOP,
                cathode,
                (capacitor.x + (cathode.y - capacitor.y), cathode.y),
                capacitor,
            ),
        ),
        vias=tuple(via(VBUS, at) for at in rises),
    )


def _reference(pads: StripPads) -> RouteStage:
    """From the reference to both comparators, straight below the package between its rows."""
    net = BoardNet.REFERENCE
    feed = pads.on(Ref.REFERENCE_FEED, net)
    first, second = (
        pads.pin(Ref.INPUT_COMPARATOR, pin)
        for pin in (DualComparatorPin.PLUS_1, DualComparatorPin.MINUS_2)
    )
    adjust, cathode = (
        pads.pin(Ref.INPUT_REFERENCE, pin)
        for pin in (ShuntReferencePin.REFERENCE, ShuntReferencePin.CATHODE)
    )
    return RouteStage(paths=(track(net, TOP, first, second, feed, adjust, cathode),))


def _overvoltage(pads: StripPads) -> RouteStage:
    """Divider and filter at their input; the output goes to the base and to the diode."""
    sense, output = BoardNet.OVERVOLTAGE_SENSE, BoardNet.OVERVOLTAGE_N
    source, release = (
        pads.on(part, VBUS) for part in (Ref.INPUT_CAPACITOR, Ref.CLAMP_RELEASE)
    )
    top = pads.on(Ref.OVERVOLTAGE_TOP, VBUS)
    upper, lower, spikes = (
        pads.on(part, sense)
        for part in (
            Ref.OVERVOLTAGE_TOP,
            Ref.OVERVOLTAGE_BOTTOM,
            Ref.OVERVOLTAGE_FILTER,
        )
    )
    watched, says = (
        pads.on(Ref.INPUT_COMPARATOR, sense),
        pads.on(Ref.INPUT_COMPARATOR, output),
    )
    drive = pads.on(Ref.OVERVOLTAGE_DRIVE, output)
    diode = pads.on(Ref.OVERVOLTAGE_WAIT_DIODE, output)
    fork = (says.x, drive.y)
    return RouteStage(
        paths=(
            track(VBUS, TOP, source, (top.x, source.y), top),
            track(VBUS, TOP, top, (release.x, top.y - (release.x - top.x)), release),
            track(
                sense, TOP, watched, (lower.x, watched.y), (upper.x, watched.y), upper
            ),
            track(sense, TOP, (lower.x, watched.y), lower),
            track(sense, TOP, upper, spikes),
            track(output, TOP, says, fork, drive),
            track(output, TOP, fork, (diode.x, fork[1] - (fork[0] - diode.x)), diode),
        )
    )


def _low_supply(pads: StripPads) -> RouteStage:
    """The node of the divider: a row behind the comparators, and the diode in front."""
    net = BoardNet.LOW_SUPPLY_SENSE
    row = [
        pads.on(part, net)
        for part in (
            Ref.LOW_SUPPLY_HOLD,
            Ref.LOW_SUPPLY_TOP,
            Ref.LOW_SUPPLY_BOTTOM,
            Ref.LOW_SUPPLY_FILTER,
            Ref.LOW_SUPPLY_OUTPUT_SHARE,
        )
    ]
    pin = pads.on(Ref.INPUT_COMPARATOR, net)
    diode = pads.on(Ref.OVERVOLTAGE_WAIT_DIODE, net)
    dive, rise = ((SENSE_COLUMN_X_MM, y) for y in (SENSE_DIVE_Y_MM, SENSE_RISE_Y_MM))
    return RouteStage(
        paths=(
            track(net, TOP, *row),
            track(net, TOP, pin, (pin.x, row[0].y)),
            track(net, TOP, (dive[0], row[0].y), dive),
            track(net, BOTTOM, dive, rise),
            track(net, TOP, rise, (diode.x, rise[1]), diode),
        ),
        vias=(via(net, dive), via(net, rise)),
    )


def _supply_good(pads: StripPads) -> RouteStage:
    """The output for a good supply: to the wait, the hold, and the resistor of the base."""
    net, wait = BoardNet.SUPPLY_GOOD, BoardNet.SWITCH_WAIT
    pin, drive = pads.on(Ref.INPUT_COMPARATOR, net), pads.on(Ref.WAIT_DRIVE, net)
    discharge, hold = (
        pads.on(Ref.WAIT_DISCHARGE, net),
        pads.on(Ref.LOW_SUPPLY_HOLD, net),
    )
    lane = GOOD_LANE_Y_MM
    dive, rise = (GOOD_DIVE_X_MM, lane), (GOOD_RISE_X_MM, drive.y)
    slow, capacitor = (
        pads.on(Ref.WAIT_DISCHARGE, wait),
        pads.on(Ref.WAIT_CAPACITOR, wait),
    )
    return RouteStage(
        paths=(
            track(net, TOP, discharge, (discharge.x, lane), (pin.x, lane), dive),
            track(net, TOP, pin, (pin.x, lane)),
            track(net, TOP, discharge, (discharge.x, hold.y), hold),
            track(net, BOTTOM, *by_column(dive, dive[0], rise)),
            track(net, TOP, rise, drive),
            track(wait, TOP, slow, (slow.x, capacitor.y), capacitor),
        ),
        vias=(via(net, dive), via(net, rise)),
    )


def _rocker(pads: StripPads) -> RouteStage:
    """Supply through the series resistor to the switch, and back to the low-supply divider."""
    on, supply = BoardNet.ROCKER_ON, BoardNet.ROCKER_SUPPLY
    lead, lead_back = pads.on(Ref.ROCKER_HEADER, supply), pads.on(Ref.ROCKER_HEADER, on)
    series, load = pads.on(Ref.ROCKER_SERIES, supply), pads.on(Ref.ROCKER_LOAD, on)
    divider = pads.on(Ref.LOW_SUPPLY_TOP, on)
    probe_on, probe_supply = pads.probe(on), pads.probe(supply)
    filter_supply, filter_on = (pads.on(Ref.ROCKER_FILTER, net) for net in (VBUS, on))
    lane = ROCKER_ON_LANE_Y_MM
    return RouteStage(
        (
            track(
                VBUS,
                TOP,
                pads.on(Ref.ROCKER_SERIES, VBUS),
                (filter_supply.x, series.y),
                filter_supply,
            ),
            track(on, TOP, filter_on, (filter_on.x, lane)),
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
