"""TI TCA9554PWR: eight inputs with pull-ups, read over I2C.

Its pins stand so close together that a board needs finer copper around it. The gap and
the stubs belong to the package and are declared here. The vias do not: a board that
places this part must add the rule area that ``escape_area`` returns.
"""

from pcb.components.approved_product import approved_product
from pcb.components.dual_row_land import DualRowLand
from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    EscapeAxis,
    ModelParameter,
    Net,
    NoConnect,
    PackageClearance,
    PackageMarkings,
    PackageRouting,
    PinRole,
    Placement,
    Point,
    SpiceModel,
)
from pcb.harness.base.pcbnew.design_rules import RuleArea
from shared.components import TCA9554
from shared.electronics.tca9554 import Tca9554Pin

# TI SCPS233E p43, "Example board layout" PW0016A, 4220204/B. Only 0.20 mm lie between
# two pads, so the mask opens exactly over the copper; the drawing allows 0.05 more.
_LAND = DualRowLand(
    pad_length_mm=1.5,
    pad_width_mm=0.45,
    row_distance_mm=5.8,
    pin_pitch_mm=0.65,
    mask_margin_mm=0.0,
)

_CHANNELS = (
    Tca9554Pin.P0,
    Tca9554Pin.P1,
    Tca9554Pin.P2,
    Tca9554Pin.P3,
    Tca9554Pin.P4,
    Tca9554Pin.P5,
    Tca9554Pin.P6,
    Tca9554Pin.P7,
)

# --- Fan-out ---------------------------------------------------------------
_TRACK_MM, _GAP_MM = 0.2, 0.16
# Two vias side by side would touch, so every second pin gets a longer stub that passes
# between the vias of its neighbours.
_STUBS_MM = tuple((str(pin), 2.4 if int(pin) % 2 else 1.3) for pin in Tca9554Pin)
_AREA_VIA_MM, _AREA_DRILL_MM, _AREA_GAP_MM = 0.6, 0.3, 0.2
_AREA_HALF_WIDTH_MM, _AREA_HALF_HEIGHT_MM = 8.0, 4.0


def escape_area(name: str, placement: Placement) -> RuleArea:
    """The place around one expander in which its smaller vias and gaps are allowed.

    The board's ordinary vias are too large to stand beside the neighbouring stubs.
    """
    if placement.rotation_degrees:
        raise ValueError("the escape area fits an unturned expander only")
    return RuleArea(
        name,
        (
            placement.x_mm - _AREA_HALF_WIDTH_MM,
            placement.y_mm - _AREA_HALF_HEIGHT_MM,
            placement.x_mm + _AREA_HALF_WIDTH_MM,
            placement.y_mm + _AREA_HALF_HEIGHT_MM,
        ),
        track_width_mm=_TRACK_MM,
        clearance_mm=_AREA_GAP_MM,
        via_diameter_mm=_AREA_VIA_MM,
        via_drill_mm=_AREA_DRILL_MM,
    )


TCA9554_DEFINITION = ComponentDefinition(
    product=approved_product(TCA9554, length_along_y=True),
    pin_type=Tca9554Pin,
    courtyard=_LAND.courtyard(TCA9554.require_envelope_mm(), pins=16),
    routing=PackageRouting(
        clearance=PackageClearance(_GAP_MM, _TRACK_MM, escape_margin_mm=0.6),
        signal_axis=EscapeAxis.HORIZONTAL,
        signal_by_pin=_STUBS_MM,
        power_axis=EscapeAxis.HORIZONTAL,
        power_by_pin=_STUBS_MM,
        power_width_mm=_TRACK_MM,
    ),
    # The sensing inputs only, not the I2C protocol or the output drivers. TI SCPS233E:
    # pull-up of 100 kohm (section 8.3), at most 1 uA into a high input (section 6.5).
    spice_model=SpiceModel(
        "input_pullup_bank",
        (Tca9554Pin.SUPPLY, Tca9554Pin.GROUND, *_CHANNELS),
        (
            ModelParameter("pullup_resistance", 100e3, "ohm"),
            ModelParameter("input_leakage", 1e-6, "ampere"),
        ),
    ),
    land_pattern=_LAND.pattern(Tca9554Pin),
    markings=PackageMarkings(pin_one=Point(-2.9, 3.0), reference_at=Point(0, 3.3)),
    pin_roles={
        **dict.fromkeys(_CHANNELS, PinRole.BIDIRECTIONAL),
        Tca9554Pin.ADDRESS_0: PinRole.INPUT,
        Tca9554Pin.ADDRESS_1: PinRole.INPUT,
        Tca9554Pin.ADDRESS_2: PinRole.INPUT,
        Tca9554Pin.INTERRUPT: PinRole.OPEN_DRAIN,
        Tca9554Pin.I2C_CLOCK: PinRole.INPUT,
        Tca9554Pin.I2C_DATA: PinRole.BIDIRECTIONAL,
        Tca9554Pin.SUPPLY: PinRole.POWER_INPUT,
        Tca9554Pin.GROUND: PinRole.POWER_INPUT,
    },
)


class GpioExpander8Bit(BoardComponent[Tca9554Pin]):
    """Place one expander; the three address pins choose where it answers."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        address_0: Net,
        address_1: Net,
        address_2: Net,
        p0: Net | NoConnect,
        p1: Net | NoConnect,
        p2: Net | NoConnect,
        p3: Net | NoConnect,
        ground: Net,
        p4: Net | NoConnect,
        p5: Net | NoConnect,
        p6: Net | NoConnect,
        p7: Net | NoConnect,
        interrupt: Net | NoConnect,
        i2c_clock: Net,
        i2c_data: Net,
        supply: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=TCA9554_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                Tca9554Pin.ADDRESS_0: address_0,
                Tca9554Pin.ADDRESS_1: address_1,
                Tca9554Pin.ADDRESS_2: address_2,
                Tca9554Pin.P0: p0,
                Tca9554Pin.P1: p1,
                Tca9554Pin.P2: p2,
                Tca9554Pin.P3: p3,
                Tca9554Pin.GROUND: ground,
                Tca9554Pin.P4: p4,
                Tca9554Pin.P5: p5,
                Tca9554Pin.P6: p6,
                Tca9554Pin.P7: p7,
                Tca9554Pin.INTERRUPT: interrupt,
                Tca9554Pin.I2C_CLOCK: i2c_clock,
                Tca9554Pin.I2C_DATA: i2c_data,
                Tca9554Pin.SUPPLY: supply,
            },
        )
