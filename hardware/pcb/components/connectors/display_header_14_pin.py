"""14 right-angle pins for the ribbon of the screen (Samtec TSW-114-08-T-S-RA).

Samtec catalogue TSW-TH, page F-226, lead style -08 with -RA: pins 2.54 mm apart, 1.02 mm holes
for square pins of 0.64 mm, the plastic from 1.52 to 4.06 mm in front of the holes and the free
ends 5.84 mm long. Package axes: seen from the component side, free ends towards +X, pin 1
towards +Y, the origin in the middle of the largest body.
"""

from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    Courtyard,
    LandPattern,
    Model3D,
    Net,
    NoConnect,
    PackageMarkings,
    Pad,
    PadKind,
    PadShape,
    PinRole,
    Placement,
    Point,
    Product,
    Solid3D,
)
from shared.components import DISPLAY_CONNECTOR
from shared.components.display_connector import DISPLAY_CONNECTOR_HOLES_X_MM
from shared.components.touchscreen import TOUCHSCREEN_PIN_PITCH_MM
from shared.electronics.display_connector import DisplayConnectorPin

# Between Samtec's 1.02 and Wurth's 1.10 mm, which their drawings let grow by 0.03 and 0.1 mm.
HOLE_MM = 1.10
# A ring of 0.30 mm holds a pin that is plugged and pulled, and leaves 0.84 mm between two
# lands, room for one track of the strip.
LAND_MM = 1.70
PLASTIC_FROM_HOLES_MM, PLASTIC_MM = 1.52, 2.54
FREE_END_MM, PIN_MM = 5.84, 0.64
FIRST_PIN_Y_MM = (len(DisplayConnectorPin) - 1) / 2 * TOUCHSCREEN_PIN_PITCH_MM

_PLASTIC_X_MM = DISPLAY_CONNECTOR_HOLES_X_MM + PLASTIC_FROM_HOLES_MM + PLASTIC_MM / 2
_FREE_END_X_MM = _PLASTIC_X_MM + (PLASTIC_MM + FREE_END_MM) / 2


def pin_y_mm(pin: DisplayConnectorPin) -> float:
    return FIRST_PIN_Y_MM - (int(pin) - 1) * TOUCHSCREEN_PIN_PITCH_MM


DISPLAY_HEADER_DEFINITION = ComponentDefinition(
    product=Product(
        key=DISPLAY_CONNECTOR.key,
        manufacturer=DISPLAY_CONNECTOR.manufacturer,
        part_number=DISPLAY_CONNECTOR.mpn,
        package=DISPLAY_CONNECTOR.package,
        body_mm=DISPLAY_CONNECTOR.require_body_mm(),
        datasheet=DISPLAY_CONNECTOR.datasheet,
        description=DISPLAY_CONNECTOR.description,
    ),
    pin_type=DisplayConnectorPin,
    courtyard=Courtyard(6.0, 36.5),
    land_pattern=LandPattern(
        DisplayConnectorPin,
        tuple(
            Pad(
                pin,
                Point(DISPLAY_CONNECTOR_HOLES_X_MM, pin_y_mm(pin)),
                LAND_MM,
                LAND_MM,
                PadKind.THROUGH_HOLE,
                PadShape.RECTANGLE
                if pin is DisplayConnectorPin.FIVE_VOLTS
                else PadShape.CIRCLE,
                HOLE_MM,
                solder_mask_margin_mm=0.05,
            )
            for pin in DisplayConnectorPin
        ),
    ),
    model_3d=Model3D(
        (
            Solid3D(
                "Plastic",
                (PLASTIC_MM, DISPLAY_CONNECTOR.require_body_mm()[1], PLASTIC_MM),
                (_PLASTIC_X_MM, 0.0, PLASTIC_MM / 2),
            ),
            *(
                Solid3D(
                    f"Free end {pin}",
                    (FREE_END_MM, PIN_MM, PIN_MM),
                    (_FREE_END_X_MM, pin_y_mm(pin), PLASTIC_MM / 2),
                    (0.80, 0.65, 0.25),
                )
                for pin in DisplayConnectorPin
            ),
        )
    ),
    markings=PackageMarkings(
        pin_one=Point(DISPLAY_CONNECTOR_HOLES_X_MM, FIRST_PIN_Y_MM + 1.45),
        reference_at=Point(0.9, FIRST_PIN_Y_MM + 2.4),
        body_outline=True,
    ),
    pin_roles=dict.fromkeys(DisplayConnectorPin, PinRole.PASSIVE),
)

CARD_UNUSED = NoConnect("the module pulls its SD card select up; the card is not used")


class DisplayHeader14Pin(BoardComponent[DisplayConnectorPin]):
    """The ribbon of the screen and its touch panel, with pins named by their signal."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        five_volts: Net | NoConnect,
        ground: Net | NoConnect,
        display_select_n: Net | NoConnect,
        display_reset_n: Net | NoConnect,
        data_or_command: Net | NoConnect,
        data_to_display: Net | NoConnect,
        clock: Net | NoConnect,
        backlight: Net | NoConnect,
        data_from_display: Net | NoConnect,
        touch_clock: Net | NoConnect,
        touch_reset_n: Net | NoConnect,
        touch_data: Net | NoConnect,
        touch_interrupt_n: Net | NoConnect,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=DISPLAY_HEADER_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                DisplayConnectorPin.FIVE_VOLTS: five_volts,
                DisplayConnectorPin.GROUND: ground,
                DisplayConnectorPin.DISPLAY_SELECT_N: display_select_n,
                DisplayConnectorPin.DISPLAY_RESET_N: display_reset_n,
                DisplayConnectorPin.DATA_OR_COMMAND: data_or_command,
                DisplayConnectorPin.DATA_TO_DISPLAY: data_to_display,
                DisplayConnectorPin.CLOCK: clock,
                DisplayConnectorPin.BACKLIGHT: backlight,
                DisplayConnectorPin.DATA_FROM_DISPLAY: data_from_display,
                DisplayConnectorPin.TOUCH_CLOCK: touch_clock,
                DisplayConnectorPin.TOUCH_RESET_N: touch_reset_n,
                DisplayConnectorPin.TOUCH_DATA: touch_data,
                DisplayConnectorPin.TOUCH_INTERRUPT_N: touch_interrupt_n,
                DisplayConnectorPin.CARD_SELECT_N: CARD_UNUSED,
            },
        )
