"""The finest sizes that PCBWay makes, beside the finest of this board.

PCBWay sorts them in columns: "Normal process" is the regular one, "Medium difficulty" the
advanced one, which costs more and gets a review. Here is the only place that says which of the
two each size of the board meets, and `tests/shop_limits_test.py` holds it against the board.

Read on 2026-12-29 from pcbway.com/capabilities.html, for six layers with 35 um of copper on each.
PCBWay counts in mil and itself writes 0.1 mm for 4 mil, so the sizes of the solder mask and
of the pads are rounded in the same way.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ShopLimit:
    """The least that each column allows, and the least on this board, in millimetres."""

    regular_mm: float
    advanced_mm: float
    board_mm: float

    @property
    def is_regular(self) -> bool:
        return self.board_mm >= self.regular_mm


# KiCad's rule check holds these on the whole board, see `design_rules.py`. For the ring of a
# via the general table asks for more than the 5 mil and 4 mil of the advanced one.
OUTSIDE_TRACK = ShopLimit(0.127, 0.127, 0.127)
OUTSIDE_GAP = ShopLimit(0.1524, 0.127, 0.16)
# No track runs inside, so this is the narrowest web of a plane.
INSIDE_TRACK = ShopLimit(0.1016, 0.1016, 0.20)
INSIDE_GAP = ShopLimit(0.127, 0.1016, 0.16)
VIA_RING = ShopLimit(0.15, 0.1016, 0.15)
VIA_TO_VIA = ShopLimit(0.2794, 0.2794, 0.28)
# From any hole to the copper of another net on an inner layer.
HOLE_TO_COPPER = ShopLimit(0.2032, 0.1651, 0.25)
# A finer drill costs extra.
DRILL = ShopLimit(0.20, 0.15, 0.20)
EDGE = ShopLimit(0.25, 0.20, 0.50)

# The rule check does not know these, so tests measure them on the routed board.
PART_RING = ShopLimit(0.254, 0.2032, 0.254)
PART_HOLE_TO_HOLE = ShopLimit(0.4064, 0.3556, 0.835)
PLATED_SLOT = ShopLimit(0.50, 0.50, 0.60)
# The narrowest pad for soldering, "SMT width" on the page. The eFuse has the only advanced size
# of the board: its four middle pads and the arms of its four corner pads. TI draws them like this.
SMT_PAD_WIDTH = ShopLimit(0.30, 0.2286, 0.25)
# How far the opening of the solder mask reaches past a pad, and the bridge of green mask that
# has to stay between two openings.
MASK_OPENING = ShopLimit(0.05, 0.0381, 0.05)
MASK_BRIDGE = ShopLimit(0.10, 0.0762, 0.10)
PRINT_WIDTH = ShopLimit(0.15, 0.15, 0.15)
PRINT_HEIGHT = ShopLimit(0.80, 0.80, 1.00)

# No track is made any finer than this, whatever it costs.
NARROWEST_TRACK_MM = 0.10
# The thickest board that a drill of 0.2 mm goes through.
THICKEST_BOARD_MM = 1.6
LARGEST_BOARD_MM = (560.0, 1150.0)
# How much longer than wide a slot has to be.
SLOT_RATIO = 2.0
