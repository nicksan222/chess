"""The impedance of a track agrees with calculations that work in another way."""

from math import isclose, sqrt

import pytest

from pcb.board.signals.clock_edges import track
from pcb.board.signals.outer_track import IMPEDANCES, outer_track
from pcb.board.stackup import OUTER_DIELECTRIC
from pcb.harness.checks.pcbnew.coupled_tracks import coupled_tracks

# Width of a track, then its impedance by finite elements: the same cross-section on another
# grid, solved by another program that was made for this comparison.
KNOWN_OHMS = {0.127: 57.3, 0.20: 46.8, 0.31: 36.9}
EVERY_WIDTH = pytest.mark.parametrize("width_mm", KNOWN_OHMS)


def check_ohms(width_mm: float, ohms: float) -> None:
    """The middle has to be right, because the 15 % either way are for the board maker."""
    if abs(ohms / KNOWN_OHMS[width_mm] - 1) > 0.03:
        raise ValueError(f"{ohms:.1f} ohm at {width_mm} mm, not {KNOWN_OHMS[width_mm]}")


@EVERY_WIDTH
def test_the_impedance_agrees_with_another_calculation(width_mm: float) -> None:
    check_ohms(width_mm, outer_track(width_mm).ohms)


@pytest.mark.parametrize(("width_mm", "estimate_ohms"), [(0.127, 59.5), (0.20, 46.7)])
def test_the_usual_estimate_lies_within_the_tolerance(
    width_mm: float, estimate_ohms: float
) -> None:
    """IPC-2141 for tracks of 35 um copper, 0.1195 mm above ground, without a solder mask."""
    low, high = IMPEDANCES
    assert low < estimate_ohms / outer_track(width_mm).ohms < high


@EVERY_WIDTH
def test_a_thin_and_bare_track_is_noticed(width_mm: float) -> None:
    """The model of `coupled_tracks.py` leaves out the thickness and the solder mask."""
    bare = coupled_tracks((0.0,), (width_mm,), OUTER_DIELECTRIC)
    ohms = sqrt(1000 * bare.nanohenries[0][0] / bare.picofarads[0][0])
    with pytest.raises(ValueError, match="ohm at"):
        check_ohms(width_mm, ohms)


@EVERY_WIDTH
def test_an_edge_runs_at_half_the_speed_of_light(width_mm: float) -> None:
    """And a little faster, as on any FR-4 board."""
    assert 6.0e-12 < outer_track(width_mm).seconds < 6.6e-12


def test_a_simulated_track_gets_the_tolerance_around_the_middle() -> None:
    line, copper = track(100.0, 0.2), outer_track(0.2)
    low, high = line.ohms
    assert isclose(low, 0.85 * copper.ohms)
    assert isclose(high, 1.15 * copper.ohms)
    assert isclose(line.seconds, 100 * copper.seconds)
