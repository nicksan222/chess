"""TI DRV5032FADBZR: tells whether a piece stands on its square.

Either pole of the magnet under a piece pulls the output low; without one the output
drives high. Because it always drives, the expander pin that reads it must stay an
input: a second driver on the same net would work against it.
"""

from pcb.components.approved_product import approved_product
from pcb.components.chip_land import COURTYARD_MARGIN_MM, SOLDER_MASK_MARGIN_MM
from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    Courtyard,
    LandPattern,
    ModelParameter,
    Net,
    PackageMarkings,
    PackageRouting,
    Pad,
    PinRole,
    Placement,
    Point,
    SpiceModel,
)
from shared.components import HALL_SENSOR
from shared.electronics.hall_sensor import HallSensorPin

# TI SLVSDC7H p31, "Example board layout" DBZ0003A, 4214838/F.
_PAD_LENGTH_MM, _PAD_WIDTH_MM = 1.3, 0.6
_COLUMN_X_MM, _ROW_Y_MM = 1.05, 0.95
# The shared layout sets the sensor and its capacitor closer together than other parts.
# What the capacitor's own courtyard leaves of their gap is 0.15 mm.
_CELL_MARGIN_MM = 0.15

HALL_SENSOR_DEFINITION = ComponentDefinition(
    product=approved_product(HALL_SENSOR, length_along_y=True),
    pin_type=HallSensorPin,
    courtyard=Courtyard(
        2 * _COLUMN_X_MM + _PAD_LENGTH_MM + 2 * COURTYARD_MARGIN_MM,
        HALL_SENSOR.require_envelope_mm()[1] + 2 * _CELL_MARGIN_MM,
    ),
    routing=PackageRouting(signal_mm=3.0),
    # TI SLVSDC7H section 6.5: at 1 mA the output is at most 0.3 V above ground or
    # 0.35 V below the supply. The piece is an ideal on/off stimulus: whether its magnet
    # is strong enough is calculated in `board/piece_field.py`.
    spice_model=SpiceModel(
        "push_pull_sensor",
        (HallSensorPin.ACTIVE_LOW_OUTPUT, HallSensorPin.SUPPLY, HallSensorPin.GROUND),
        (
            ModelParameter("low_side_resistance", 300, "ohm"),
            ModelParameter("high_side_resistance", 350, "ohm"),
        ),
    ),
    land_pattern=LandPattern(
        HallSensorPin,
        tuple(
            Pad(
                pin,
                Point(x_mm, y_mm),
                _PAD_LENGTH_MM,
                _PAD_WIDTH_MM,
                solder_mask_margin_mm=SOLDER_MASK_MARGIN_MM,
            )
            for pin, x_mm, y_mm in (
                (HallSensorPin.SUPPLY, -_COLUMN_X_MM, _ROW_Y_MM),
                (HallSensorPin.ACTIVE_LOW_OUTPUT, -_COLUMN_X_MM, -_ROW_Y_MM),
                (HallSensorPin.GROUND, _COLUMN_X_MM, 0),
            )
        ),
    ),
    markings=PackageMarkings(pin_one=Point(-1.05, 1.8), reference_at=Point(0, 2.75)),
    pin_roles={
        HallSensorPin.SUPPLY: PinRole.POWER_INPUT,
        HallSensorPin.ACTIVE_LOW_OUTPUT: PinRole.OUTPUT,
        HallSensorPin.GROUND: PinRole.POWER_INPUT,
    },
)


class HallSensor(BoardComponent[HallSensorPin]):
    """Place one sensor; its output is low while a piece stands on the square."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        supply: Net,
        active_low_output: Net,
        ground: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=HALL_SENSOR_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                HallSensorPin.SUPPLY: supply,
                HallSensorPin.ACTIVE_LOW_OUTPUT: active_low_output,
                HallSensorPin.GROUND: ground,
            },
        )
