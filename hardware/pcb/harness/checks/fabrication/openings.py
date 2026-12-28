"""Whether solder stays on the pads.

An opening in the mask must not show copper of another net or the hole of a via, and
between two openings there must be enough mask for the shop to print it.
"""

import math
from collections.abc import Iterator, Sequence

from pcb.harness.base.geometry import Side

from .excellon import Hole
from .facts import FileLimits
from .gaps import gaps_among, gaps_between, is_below
from .gerber import GerberFile
from .shapes import SAME_PLACE_MM, words
from .wiring import Wiring


def opening_findings(
    mask: GerberFile,
    side: Side,
    wiring: Wiring,
    vias: Sequence[Hole],
    limits: FileLimits,
) -> Iterator[str]:
    """Look at every opening of one face, and at what lies in it or beside it."""
    openings = [item.shape for item in mask.items]
    places = [item.at for item in mask.items]
    for (one, other), bridge in gaps_among(openings, limits.mask_bridge_mm).items():
        # Two contacts of a plug may share a pad, which then has two openings.
        is_shared = math.dist(places[one], places[other]) <= SAME_PLACE_MM
        if is_below(bridge, limits.mask_bridge_mm) and not is_shared:
            yield (
                f"{mask.name}: only {max(bridge, 0):.3f} mm of mask between the openings "
                f"at {words(places[one])} and {words(places[other])}"
            )
    layer = wiring.board.outer_layer(side)
    pieces, own = wiring.board.pieces[layer], wiring.board.pieces_at(layer, places)
    copper = wiring.board.layers[layer]
    for (opening, shape), gap in gaps_between(
        openings, copper, limits.opening_gap_mm
    ).items():
        if pieces[shape] != own[opening] and is_below(gap, limits.opening_gap_mm):
            yield (
                f"{mask.name}: the opening at {words(places[opening])} comes within "
                f"{max(gap, 0):.3f} mm of {wiring.name(pieces[shape])}"
            )
    for opening, via in gaps_between(openings, [via.shape() for via in vias], 0):
        yield (
            f"{mask.name}: solder can run into the via at {words(vias[via].centre)} from "
            f"the opening at {words(places[opening])}"
        )
