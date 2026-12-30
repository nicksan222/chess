"""Estimate the rise time of an open-drain bus from its routed copper.

An open-drain bus is pulled low by a transistor and rises through a resistor that
charges every picofarad on the net. The capacitance is that of the pins, vias and
tracks; the track part follows from the routed length and width and the distance to
the reference plane.
"""

import math
from dataclasses import dataclass

import pcbnew

from pcb.harness import Net
from pcb.harness.base.pcbnew.stackup import Dielectric

from .net_copper import copper_stack, net_pads, net_tracks

# From 30 % to 70 % of the supply, the levels between which I2C times a rise.
_RISE_30_TO_70 = math.log(0.7 / 0.3)
_VACUUM_PF_PER_MM = 8.8541878128e-3
# A 0.6 mm via through a 1.6 mm board is about 0.25 pF by the usual estimate for a
# via in its plane holes. This allows twice that.
VIA_PF = 0.5


@dataclass(frozen=True, slots=True)
class BusLoad:
    """What the resistor of a bus charges beside the tracks and vias.

    ``pin_pf`` counts for every land on the net, the resistor's own included, so the result
    errs towards slow. ``plugged_pf`` is what hangs on the net from outside the board.
    """

    pin_pf: float
    plugged_pf: float = 0.0

    def __post_init__(self) -> None:
        if not all(0 <= pf < math.inf for pf in (self.pin_pf, self.plugged_pf)):
            raise ValueError("the load of a bus is a capacitance")


def outer_track_pf_per_mm(width_mm: float, dielectric: Dielectric) -> float:
    """Capacitance of a track on an outer face over a plane (Hammerstad, 1975)."""
    ratio, epsilon = width_mm / dielectric.height_mm, dielectric.epsilon_r
    spread = 1 / math.sqrt(1 + 12 / ratio)
    if ratio < 1:
        spread += 0.04 * (1 - ratio) ** 2
    effective = (epsilon + 1) / 2 + (epsilon - 1) / 2 * spread
    if ratio < 1:
        shape = 2 * math.pi / math.log(8 / ratio + ratio / 4)
    else:
        shape = ratio + 1.393 + 0.667 * math.log(ratio + 1.444)
    return effective * _VACUUM_PF_PER_MM * shape


def inner_track_pf_per_mm(width_mm: float, dielectric: Dielectric) -> float:
    """Capacitance of a track halfway between two planes (Cohn's stripline)."""
    spacing = 2 * dielectric.height_mm
    ratio = width_mm / spacing
    if ratio < 0.35:
        ratio -= (0.35 - ratio) ** 2
    return dielectric.epsilon_r * _VACUUM_PF_PER_MM * 4 * (ratio + 0.441)


def rise_time_ns(
    board: pcbnew.BOARD,
    net: Net,
    pull_up_ohm: float,
    load: BusLoad,
    dielectric: Dielectric,
) -> float:
    """The 30 % to 70 % rise time of a net with one pull-up resistor.

    Tracks on an inner layer are taken to have a plane on both sides at the
    dielectric's height. The formulas treat copper as thin and leave out the solder
    mask, so a narrow outer track has up to a quarter more.
    """
    if not 0 < pull_up_ohm < math.inf:
        raise ValueError("rise time needs a pull-up")
    top, *_, bottom = copper_stack(board)
    total_pf, routed = load.plugged_pf, False
    for track in net_tracks(board, net.label):
        if isinstance(track, pcbnew.PCB_VIA):
            total_pf += VIA_PF
            continue
        routed = True
        outer = track.GetLayer() in (top, bottom)
        density = outer_track_pf_per_mm if outer else inner_track_pf_per_mm
        start, end = track.GetStart(), track.GetEnd()
        length_mm = pcbnew.ToMM(math.hypot(end.x - start.x, end.y - start.y))
        total_pf += length_mm * density(pcbnew.ToMM(track.GetWidth()), dielectric)
    if not routed:
        raise ValueError(f"{net.label} has no routed track to measure")
    total_pf += load.pin_pf * sum(1 for _ in net_pads(board, net.label))
    # Ohms times picofarads are picoseconds.
    return _RISE_30_TO_70 * pull_up_ohm * total_pf / 1000
