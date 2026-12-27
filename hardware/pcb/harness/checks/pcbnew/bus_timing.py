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

from .net_copper import copper_stack, net_pads, net_tracks

# From 30 % to 70 % of the supply, the levels between which I2C times a rise.
_RISE_30_TO_70 = math.log(0.7 / 0.3)
_VACUUM_PF_PER_MM = 8.8541878128e-3
# A 0.6 mm via through a 1.6 mm board is about 0.25 pF by the usual estimate for a
# via in its plane holes. This allows twice that.
VIA_PF = 0.5


@dataclass(frozen=True)
class Dielectric:
    """The insulation between a track and its reference plane.

    The default is one 7628 prepreg sheet of the JLC06161H-7628 stack.
    """

    height_mm: float = 0.2104
    epsilon_r: float = 4.4

    def __post_init__(self) -> None:
        if not (0 < self.height_mm < math.inf and 1 <= self.epsilon_r < math.inf):
            raise ValueError("dielectric needs a positive height and a real material")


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
    shape = 4 * (max(ratio, 0) + 0.441)
    return dielectric.epsilon_r * _VACUUM_PF_PER_MM * shape


def rise_time_ns(
    board: pcbnew.BOARD,
    net: Net,
    pull_up_ohm: float,
    pin_capacitance_pf: float,
    dielectric: Dielectric | None = None,
) -> float:
    """The 30 % to 70 % rise time of a net with one pull-up resistor.

    ``pin_capacitance_pf`` is charged for every land on the net, the resistor's own
    included, so the result errs towards slow. Tracks on an inner layer are taken to
    have a plane on both sides at the dielectric's height. The formulas treat copper
    as thin, which costs a few percent, and nothing plugged into the board is
    included.
    """
    if not (0 < pull_up_ohm < math.inf and 0 <= pin_capacitance_pf < math.inf):
        raise ValueError("rise time needs a pull-up and a pin capacitance")
    material = dielectric or Dielectric()
    top, *_, bottom = copper_stack(board)
    total_pf, routed = 0.0, False
    for track in net_tracks(board, net.label):
        if isinstance(track, pcbnew.PCB_VIA):
            total_pf += VIA_PF
            continue
        routed = True
        outer = track.GetLayer() in (top, bottom)
        density = outer_track_pf_per_mm if outer else inner_track_pf_per_mm
        start, end = track.GetStart(), track.GetEnd()
        length_mm = pcbnew.ToMM(math.hypot(end.x - start.x, end.y - start.y))
        total_pf += length_mm * density(pcbnew.ToMM(track.GetWidth()), material)
    if not routed:
        raise ValueError(f"{net.label} has no routed track to measure")
    total_pf += pin_capacitance_pf * sum(1 for _ in net_pads(board, net.label))
    # Ohms times picofarads are picoseconds.
    return _RISE_30_TO_70 * pull_up_ohm * total_pf / 1000
