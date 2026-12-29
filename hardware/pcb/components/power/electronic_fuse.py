"""TI TPS259470ARPWR: the eFuse between the USB-C input and the 5 V supply.

It limits the current, switches on slowly, blocks reverse current and cuts off a supply
that is too high. Pin 3 stays open. Pin 4 reports a fault and goes to nothing but its
pull-up and a test pad, so the substitute part fits as well, where pin 4 is an input.

Every setting leaves the package through a via, because its parts stand in rows beside
it. Copper leaves the two supply bars at both ends: TI asks for wide, short connections
and for many vias, which spread the current over the bars and carry the heat away
(SLVSFC9C section 8.4.1).
"""

from itertools import chain

from pcb.components.approved_product import approved_product
from pcb.components.chip_land import SOLDER_MASK_MARGIN_MM
from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    Courtyard,
    LandPattern,
    Net,
    NoConnect,
    PackageClearance,
    PackageMarkings,
    PackagePath,
    PackageRouting,
    PackageVia,
    Pad,
    PadShape,
    PasteOpening,
    PinRole,
    Placement,
    Point,
)
from shared.components import EFUSE
from shared.electronics.efuse import EfusePin

# --- Land: TI SLVSFC9C p73, "Example board layout" RPW0010A, 4225183/A -----
_SIDE_X_MM = 0.9
_INNER_Y_MM, _CORNER_Y_MM = 0.225, 0.7
_SIDE_LENGTH_MM, _INNER_WIDTH_MM, _CORNER_WIDTH_MM = 0.6, 0.25, 0.3
# The bars of the supply pins reach further up and down than the corner pads.
_BAR_X_MM, _BAR_WIDTH_MM, _BAR_LENGTH_MM = 0.25, 0.3, 2.4
_COURTYARD_MARGIN_MM = 0.25

# --- Stencil: the same data sheet, p74, "Example stencil design" ------------
# It is 0.1 mm thick. The four inner pads are open over their whole land.
_BAR_PASTE_WIDTH_MM, _BAR_PASTE_LENGTH_MM, _BAR_PASTE_Y_MM = 0.28, 1.06, 0.63
# The bar and the arm of a corner pad, each measured over the whole L.
_CORNER_PASTE_WIDTH_MM, _CORNER_PASTE_Y_MM = 0.275, _INNER_Y_MM + 0.4625
_ARM_PASTE_WIDTH_MM, _ARM_PASTE_LENGTH_MM = 0.225, 0.65
_ARM_PASTE_X_MM, _ARM_PASTE_Y_MM = 1.425 / 2, 1.75 / 2


def _corner_paste(across: int, up: int) -> tuple[PasteOpening, ...]:
    """An L of two rectangles. The free 7 % of the land lies along its inner angle."""
    return (
        PasteOpening(
            Point(0, up * (_CORNER_PASTE_Y_MM - _CORNER_Y_MM)),
            _SIDE_LENGTH_MM,
            _CORNER_PASTE_WIDTH_MM,
        ),
        PasteOpening(
            Point(
                across * (_ARM_PASTE_X_MM - _SIDE_X_MM),
                up * (_ARM_PASTE_Y_MM - _CORNER_Y_MM),
            ),
            _ARM_PASTE_WIDTH_MM,
            _ARM_PASTE_LENGTH_MM,
        ),
    )


def _corner_pad(pin: EfusePin, across: int, up: int) -> Pad[EfusePin]:
    """An L: the bar of the pin and an arm on its inner end, away from the middle."""
    inner, outer = -0.3 * across, -0.05 * across
    return Pad(
        pin,
        Point(across * _SIDE_X_MM, up * _CORNER_Y_MM),
        _SIDE_LENGTH_MM,
        _CORNER_WIDTH_MM,
        shape=PadShape.CUSTOM,
        solder_mask_margin_mm=SOLDER_MASK_MARGIN_MM,
        polygon=(
            Point(inner, 0),
            Point(outer, 0),
            Point(outer, 0.5 * up),
            Point(inner, 0.5 * up),
        ),
        paste_openings=_corner_paste(across, up),
    )


def _inner_pad(pin: EfusePin, across: int, up: int) -> Pad[EfusePin]:
    """A pin beside the middle of the package, between two corner pads."""
    return Pad(
        pin,
        Point(across * _SIDE_X_MM, up * _INNER_Y_MM),
        _SIDE_LENGTH_MM,
        _INNER_WIDTH_MM,
        solder_mask_margin_mm=SOLDER_MASK_MARGIN_MM,
    )


def _supply_bar(pin: EfusePin, across: int) -> Pad[EfusePin]:
    """One of the two long pads in the middle, with its paste in two pieces."""
    return Pad(
        pin,
        Point(across * _BAR_X_MM, 0),
        _BAR_WIDTH_MM,
        _BAR_LENGTH_MM,
        solder_mask_margin_mm=SOLDER_MASK_MARGIN_MM,
        paste_openings=tuple(
            PasteOpening(
                Point(0, up * _BAR_PASTE_Y_MM),
                _BAR_PASTE_WIDTH_MM,
                _BAR_PASTE_LENGTH_MM,
            )
            for up in (1, -1)
        ),
    )


_LAND = LandPattern(
    EfusePin,
    (
        _corner_pad(EfusePin.ENABLE_UVLO, -1, 1),
        _inner_pad(EfusePin.OVERVOLTAGE_LOCKOUT, -1, 1),
        _inner_pad(EfusePin.AUXILIARY_OFF, -1, -1),
        _corner_pad(EfusePin.FAULT_N, -1, -1),
        _supply_bar(EfusePin.INPUT, -1),
        _supply_bar(EfusePin.OUTPUT, 1),
        _corner_pad(EfusePin.SLEW_RATE, 1, -1),
        _inner_pad(EfusePin.GROUND, 1, -1),
        _inner_pad(EfusePin.CURRENT_LIMIT, 1, 1),
        _corner_pad(EfusePin.OVERCURRENT_TIMER, 1, 1),
    ),
)

# --- Copper that belongs to the package ------------------------------------
# Between the pads there is room for 0.20 mm tracks 0.16 mm apart, up to 0.60 mm outside
# the courtyard. The four supply necks are as wide as the gap between the bars allows.
_CLEARANCE = PackageClearance(
    clearance_mm=0.16, track_width_mm=0.2, escape_margin_mm=0.6
)
_SETTING_WIDTH_MM, _NECK_WIDTH_MM = 0.31, 0.35
_NORTH_WIDTH_MM, _SOUTH_WIDTH_MM = 0.8, 1.5
_NORTH_Y_MM, _SOUTH_Y_MM = 1.95, -3.9
# The upper row keeps clear of the name between the bars, the lower one of the ground
# vias of the output capacitors to the right.
_OUTPUT_VIAS_MM = (
    *((x_mm, _NORTH_Y_MM) for x_mm in (2.0, 3.1, 4.2)),
    *((x_mm, _SOUTH_Y_MM) for x_mm in (0.8, 1.95, 3.1)),
)


def _path(
    pin: EfusePin, width_mm: float, *points: tuple[float, float], via: bool = False
) -> PackagePath:
    return PackagePath(pin, tuple(Point(x, y) for x, y in points), width_mm, via)


def _setting(pin: EfusePin, *points: tuple[float, float]) -> tuple[PackagePath, ...]:
    """A track from a side pad to its own via, narrow only between the pads."""
    return (
        _path(pin, _CLEARANCE.track_width_mm, *points[:-1]),
        _path(pin, _SETTING_WIDTH_MM, *points[-2:], via=True),
    )


_SETTINGS = {
    "enable": _setting(EfusePin.ENABLE_UVLO, (-0.9, 0.7), (-1.7, 0.7), (-2.2, 0.75)),
    "overvoltage": _setting(
        EfusePin.OVERVOLTAGE_LOCKOUT,
        (-0.9, 0.225),
        (-1.45, 0.225),
        (-1.85, -0.17),
        (-3.2, -0.17),
    ),
    "fault": _setting(
        EfusePin.FAULT_N, (-0.9, -0.7), (-1.4, -0.7), (-1.8, -0.98), (-2.15, -1.2)
    ),
    "timer": _setting(EfusePin.OVERCURRENT_TIMER, (0.9, 0.7), (1.7, 0.7), (2.2, 0.75)),
    "current_limit": _setting(
        EfusePin.CURRENT_LIMIT,
        (0.9, 0.225),
        (1.45, 0.225),
        (1.85, -0.17),
        (3.2, -0.17),
    ),
    "ground": _setting(
        EfusePin.GROUND, (0.9, -0.225), (1.3, -0.225), (1.9, -0.88), (2.1, -1.1)
    ),
    "slew_rate": _setting(
        EfusePin.SLEW_RATE,
        (0.9, -0.7),
        (1.05, -0.85),
        (1.05, -1.3),
        (1.75, -2.0),
        (2.2, -2.3),
    ),
}
_SUPPLIES = {
    "input_north": _path(
        EfusePin.INPUT, _NORTH_WIDTH_MM, (-0.81, _NORTH_Y_MM), (-3.6, _NORTH_Y_MM)
    ),
    "input_south": _path(
        EfusePin.INPUT, _SOUTH_WIDTH_MM, (-0.96, -2.3), (-0.96, _SOUTH_Y_MM)
    ),
    "output_north": _path(
        EfusePin.OUTPUT, _NORTH_WIDTH_MM, (0.81, _NORTH_Y_MM), (4.2, _NORTH_Y_MM)
    ),
    "output_south": _path(
        EfusePin.OUTPUT, _SOUTH_WIDTH_MM, (0.96, _SOUTH_Y_MM), (3.1, _SOUTH_Y_MM)
    ),
}
_NECKS = tuple(
    _path(pin, _NECK_WIDTH_MM, *((across * x, y) for x, y in points))
    for pin, across in ((EfusePin.INPUT, -1), (EfusePin.OUTPUT, 1))
    for points in (
        ((0.26, 1.05), (0.26, 1.4), (0.81, _NORTH_Y_MM)),
        ((0.26, -1.05), (0.26, -1.4), (0.96, -2.1), (0.96, _SOUTH_Y_MM)),
    )
)

EFUSE_DEFINITION = ComponentDefinition(
    product=approved_product(EFUSE),
    pin_type=EfusePin,
    courtyard=Courtyard(
        2 * (_SIDE_X_MM + _SIDE_LENGTH_MM / 2 + _COURTYARD_MARGIN_MM),
        _BAR_LENGTH_MM + 2 * _COURTYARD_MARGIN_MM,
    ),
    routing=PackageRouting(
        paths=(*_NECKS, *_SUPPLIES.values(), *chain(*_SETTINGS.values())),
        vias=tuple(
            PackageVia(EfusePin.OUTPUT, Point(x_mm, y_mm))
            for x_mm, y_mm in _OUTPUT_VIAS_MM
        ),
        ports=(
            *((name, path.points[-1]) for name, path in _SUPPLIES.items()),
            *((name, paths[-1].points[-1]) for name, paths in _SETTINGS.items()),
        ),
        clearance=_CLEARANCE,
    ),
    land_pattern=_LAND,
    markings=PackageMarkings(pin_one=Point(-1.65, 1.4), reference_at=Point(0.2, 1.95)),
    pin_roles={
        EfusePin.ENABLE_UVLO: PinRole.INPUT,
        EfusePin.OVERVOLTAGE_LOCKOUT: PinRole.INPUT,
        EfusePin.AUXILIARY_OFF: PinRole.OPEN_DRAIN,
        EfusePin.FAULT_N: PinRole.OPEN_DRAIN,
        EfusePin.INPUT: PinRole.POWER_INPUT,
        EfusePin.OUTPUT: PinRole.POWER_OUTPUT,
        # Analog outputs: each sends a set current into its own resistor or capacitor.
        EfusePin.SLEW_RATE: PinRole.OUTPUT,
        EfusePin.CURRENT_LIMIT: PinRole.OUTPUT,
        EfusePin.OVERCURRENT_TIMER: PinRole.OUTPUT,
        EfusePin.GROUND: PinRole.POWER_INPUT,
    },
)


class ElectronicFuse(BoardComponent[EfusePin]):
    """Place the eFuse; the type of ``auxiliary_off`` keeps pin 3 open."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        enable_uvlo: Net,
        overvoltage_lockout: Net,
        auxiliary_off: NoConnect,
        fault_n: Net | NoConnect,
        input: Net,
        output: Net,
        slew_rate: Net,
        ground: Net,
        current_limit: Net,
        overcurrent_timer: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=EFUSE_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                EfusePin.ENABLE_UVLO: enable_uvlo,
                EfusePin.OVERVOLTAGE_LOCKOUT: overvoltage_lockout,
                EfusePin.AUXILIARY_OFF: auxiliary_off,
                EfusePin.FAULT_N: fault_n,
                EfusePin.INPUT: input,
                EfusePin.OUTPUT: output,
                EfusePin.SLEW_RATE: slew_rate,
                EfusePin.GROUND: ground,
                EfusePin.CURRENT_LIMIT: current_limit,
                EfusePin.OVERCURRENT_TIMER: overcurrent_timer,
            },
        )
