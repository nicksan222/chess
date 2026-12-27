"""TI TPS2553DBVR: the switch and current limit of the LED supply.

It turns the LEDs on and keeps a shorted LED from pulling the Pi's supply down. Its
capacitors stand to the left and right, so the wide supply copper leaves sideways and
the two logic pins go straight down.
"""

from pcb.components.approved_product import approved_product
from pcb.components.dual_row_land import DualRowLand
from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    EscapeAxis,
    Net,
    NoConnect,
    PackageMarkings,
    PackagePath,
    PackageRouting,
    PinRole,
    Placement,
    Point,
)
from shared.components import LED_CURRENT_SWITCH
from shared.electronics.led_current_switch import LedCurrentSwitchPin

# TI SLVS841 p37, "Example board layout" DBV0006A, 4214840/G.
_LAND = DualRowLand(
    pad_length_mm=1.1, pad_width_mm=0.6, row_distance_mm=2.6, pin_pitch_mm=0.95
)

# The supply tracks lie off the middle of their pads, so that a ground via beside pin 2
# keeps its gap. The input comes up from the 5 V plane at the end of its track.
_SUPPLY_WIDTH_MM, _SUPPLY_Y_MM, _SUPPLY_END_X_MM = 0.9, 1.2, 2.9
_INPUT = PackagePath(
    LedCurrentSwitchPin.INPUT,
    (Point(-1.3, _SUPPLY_Y_MM), Point(-_SUPPLY_END_X_MM, _SUPPLY_Y_MM)),
    _SUPPLY_WIDTH_MM,
    via=True,
)
_OUTPUT = PackagePath(
    LedCurrentSwitchPin.OUTPUT,
    (Point(1.3, _SUPPLY_Y_MM), Point(_SUPPLY_END_X_MM, _SUPPLY_Y_MM)),
    _SUPPLY_WIDTH_MM,
)
# TI asks for the shortest way to the limit resistor, which stands below the package.
_LIMIT = PackagePath(
    LedCurrentSwitchPin.CURRENT_LIMIT,
    (Point(1.3, 0), Point(2.4, 0), Point(2.4, -2.9)),
    0.31,
)

LED_CURRENT_SWITCH_DEFINITION = ComponentDefinition(
    product=approved_product(LED_CURRENT_SWITCH, length_along_y=True),
    pin_type=LedCurrentSwitchPin,
    courtyard=_LAND.courtyard(LED_CURRENT_SWITCH.require_envelope_mm(), pins=6),
    routing=PackageRouting(
        paths=(_INPUT, _OUTPUT, _LIMIT),
        ports=(
            ("input", _INPUT.points[-1]),
            ("output", _OUTPUT.points[-1]),
            ("current_limit", _LIMIT.points[-1]),
        ),
        signal_axis=EscapeAxis.VERTICAL,
        signal_mm=1.45,
        power_axis=EscapeAxis.HORIZONTAL,
    ),
    land_pattern=_LAND.pattern(LedCurrentSwitchPin),
    markings=PackageMarkings(pin_one=Point(-1.4, 1.85), reference_at=Point(0.5, 2.5)),
    pin_roles={
        LedCurrentSwitchPin.INPUT: PinRole.POWER_INPUT,
        LedCurrentSwitchPin.GROUND: PinRole.POWER_INPUT,
        LedCurrentSwitchPin.ENABLE: PinRole.INPUT,
        LedCurrentSwitchPin.FAULT_N: PinRole.OPEN_DRAIN,
        LedCurrentSwitchPin.CURRENT_LIMIT: PinRole.OUTPUT,
        LedCurrentSwitchPin.OUTPUT: PinRole.POWER_OUTPUT,
    },
)


class LedCurrentSwitch(BoardComponent[LedCurrentSwitchPin]):
    """Place the switch; a high ``enable`` turns the output on."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        input: Net,
        ground: Net,
        enable: Net,
        fault_n: Net | NoConnect,
        current_limit: Net,
        output: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=LED_CURRENT_SWITCH_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                LedCurrentSwitchPin.INPUT: input,
                LedCurrentSwitchPin.GROUND: ground,
                LedCurrentSwitchPin.ENABLE: enable,
                LedCurrentSwitchPin.FAULT_N: fault_n,
                LedCurrentSwitchPin.CURRENT_LIMIT: current_limit,
                LedCurrentSwitchPin.OUTPUT: output,
            },
        )
