"""How many of each loose part one board takes.

Role: the parts that no circuit-board list knows, for the purchase list. Counts follow
from the places in `dimensions`, so another screw position is another screw to buy. The
numbers are what one board uses; buy a second screen and a few magnets as spares.
"""

from collections.abc import Mapping
from types import MappingProxyType

from shared.components import (
    DISPLAY_CABLE,
    LED_DIFFUSER,
    MICRO_SD,
    PCB_SCREW,
    PCB_WASHER,
    PI_SPACER,
    PI_SPACER_SCREW,
    PIECE_MAGNET,
    PLATE_SCREW,
    POWER_SUPPLY,
    POWER_SUPPLY_27W,
    POWER_SWITCH,
    RASPBERRY_PI,
    ROCKER_LEAD,
    RUBBER_FOOT,
    SCREEN_SCREW,
    SCREEN_SHIM,
    SCREEN_WASHER,
    THREADED_INSERT,
    TOUCHSCREEN,
)
from shared.dimensions import (
    BOARD_SQUARES,
    CASE_FOOT_POSITIONS_MM,
    CASE_HATCH_SCREW_POSITIONS_MM,
    PCB_SUPPORT_POSITIONS_MM,
    PI_REFERENCE_MODEL,
    SCREEN_POST_POSITIONS_MM,
    TILE_PLATE_SCREW_POSITIONS_MM,
    pi_spacer_positions,
)

_BOARD_SCREWS = len(PCB_SUPPORT_POSITIONS_MM)
_PLATE_AND_HATCH_SCREWS = len(TILE_PLATE_SCREW_POSITIONS_MM) + len(
    CASE_HATCH_SCREW_POSITIONS_MM
)
_SCREEN_POSTS = len(SCREEN_POST_POSITIONS_MM)
# 0.5, 0.2, 0.2 and 0.1 mm make the nominal stack of 1.0 mm.
_SHIMS_PER_POST = 4
_PI_SPACERS = len(pi_spacer_positions(PI_REFERENCE_MODEL))
_CHESS_PIECES = 32

# Pieces per board, by component key.
OFF_BOARD_QUANTITIES: Mapping[str, int] = MappingProxyType(
    {
        RASPBERRY_PI.key: 1,
        MICRO_SD.key: 1,
        POWER_SUPPLY.key: 1,
        TOUCHSCREEN.key: 1,
        DISPLAY_CABLE.key: 1,
        POWER_SWITCH.key: 1,
        ROCKER_LEAD.key: 1,
        PI_SPACER.key: _PI_SPACERS,
        PI_SPACER_SCREW.key: 2 * _PI_SPACERS,
        PCB_SCREW.key: _BOARD_SCREWS,
        PCB_WASHER.key: _BOARD_SCREWS,
        PLATE_SCREW.key: _PLATE_AND_HATCH_SCREWS,
        THREADED_INSERT.key: _BOARD_SCREWS + _PLATE_AND_HATCH_SCREWS,
        SCREEN_SCREW.key: _SCREEN_POSTS,
        SCREEN_WASHER.key: _SCREEN_POSTS,
        SCREEN_SHIM.key: _SHIMS_PER_POST * _SCREEN_POSTS,
        RUBBER_FOOT.key: len(CASE_FOOT_POSITIONS_MM),
        LED_DIFFUSER.key: len(tuple(BOARD_SQUARES)),
        PIECE_MAGNET.key: _CHESS_PIECES,
    }
)

# Approved parts that are bought instead of another one: key to the part it replaces.
ALTERNATIVES: Mapping[str, str] = MappingProxyType(
    {POWER_SUPPLY_27W.key: POWER_SUPPLY.key}
)
