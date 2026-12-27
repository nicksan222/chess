"""Opsco SK9822-A: the LED that lights one square.

Data and clock enter on the right and leave on the left for the next LED, seen from the
light side with the supply pins at the top.
"""

from pcb.components.approved_product import approved_product
from pcb.components.chip_land import COURTYARD_MARGIN_MM, SOLDER_MASK_MARGIN_MM
from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    Courtyard,
    EscapeAxis,
    LandPattern,
    Model3D,
    Net,
    NoConnect,
    PackageMarkings,
    PackageRouting,
    Pad,
    PinRole,
    Placement,
    Point,
    Solid3D,
)
from shared.components import SK9822
from shared.electronics.sk9822 import Sk9822Pin

# Opsco SK9822-A-000 sheet, Rev. B/0, p5 "PCB recommended pad size": 3.4 between the two
# columns and 0.4 between the rows, 4.4 over all rows. Page 4 gives the pin order.
_PAD_LENGTH_MM, _PAD_WIDTH_MM = 1.8, 1.2
_COLUMN_X_MM, _ROW_Y_MM = 2.6, 1.6
_BODY_MM = SK9822.require_body_mm()

SK9822_DEFINITION = ComponentDefinition(
    product=approved_product(SK9822),
    model_3d=Model3D(
        (Solid3D("Body", _BODY_MM, (0, 0, _BODY_MM[2] / 2), (0.78, 0.86, 0.92)),),
        fidelity="datasheet body envelope",
    ),
    pin_type=Sk9822Pin,
    # The pads reach further left and right, the largest package further up and down.
    courtyard=Courtyard(
        2 * _COLUMN_X_MM + _PAD_LENGTH_MM + 2 * COURTYARD_MARGIN_MM,
        SK9822.require_envelope_mm()[1] + 2 * COURTYARD_MARGIN_MM,
    ),
    routing=PackageRouting(power_mm=1.25, power_axis=EscapeAxis.VERTICAL),
    land_pattern=LandPattern(
        Sk9822Pin,
        tuple(
            Pad(
                pin,
                Point(x_mm, y_mm),
                _PAD_LENGTH_MM,
                _PAD_WIDTH_MM,
                solder_mask_margin_mm=SOLDER_MASK_MARGIN_MM,
            )
            for pin, x_mm, y_mm in (
                (Sk9822Pin.DATA_IN, _COLUMN_X_MM, -_ROW_Y_MM),
                (Sk9822Pin.CLOCK_IN, _COLUMN_X_MM, 0),
                (Sk9822Pin.GROUND, _COLUMN_X_MM, _ROW_Y_MM),
                (Sk9822Pin.FIVE_VOLTS, -_COLUMN_X_MM, _ROW_Y_MM),
                (Sk9822Pin.CLOCK_OUT, -_COLUMN_X_MM, 0),
                (Sk9822Pin.DATA_OUT, -_COLUMN_X_MM, -_ROW_Y_MM),
            )
        ),
    ),
    markings=PackageMarkings(pin_one=Point(2.6, -2.9), reference_at=Point(0, -3.3)),
    pin_roles={
        Sk9822Pin.DATA_IN: PinRole.INPUT,
        Sk9822Pin.CLOCK_IN: PinRole.INPUT,
        Sk9822Pin.GROUND: PinRole.POWER_INPUT,
        Sk9822Pin.FIVE_VOLTS: PinRole.POWER_INPUT,
        Sk9822Pin.CLOCK_OUT: PinRole.OUTPUT,
        Sk9822Pin.DATA_OUT: PinRole.OUTPUT,
    },
)


class ClockedRgbLed(BoardComponent[Sk9822Pin]):
    """Place one LED; the last one of the chain leaves its outputs open."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        data_in: Net,
        clock_in: Net,
        ground: Net,
        five_volts: Net,
        clock_out: Net | NoConnect,
        data_out: Net | NoConnect,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=SK9822_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                Sk9822Pin.DATA_IN: data_in,
                Sk9822Pin.CLOCK_IN: clock_in,
                Sk9822Pin.GROUND: ground,
                Sk9822Pin.FIVE_VOLTS: five_volts,
                Sk9822Pin.CLOCK_OUT: clock_out,
                Sk9822Pin.DATA_OUT: data_out,
            },
        )
