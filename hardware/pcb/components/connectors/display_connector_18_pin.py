"""18-contact 0.5 mm connector for the screen cable (HCTL HC-FPC-05-09-18RLTAG).

Lands follow HCTL drawing HC-FPC-05-09-NRLTAG, sheet 1/1, revision A, "Recommended PCB
mounting pattern", row of 18 contacts. Hirose prints the same numbers for the substitute
FH34SRJ-18S-0.5SH(50) (FH34 catalogue, pages 8 and 9), so both parts fit. The makers
count the contacts from opposite ends: contact 1 is always the VCC end of the cable here.

Package axes: seen from the component side, mouth towards -Y, contact 1 towards -X, the
origin in the middle of the 5.0 mm of depth that the open lever needs.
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
    PackagePath,
    PackageRouting,
    Pad,
    PasteOpening,
    PinRole,
    Placement,
    Point,
    Product,
    Solid3D,
)
from pcb.harness.base.pcbnew.design_rules import RuleArea
from shared.components import DISPLAY_CONNECTOR
from shared.components.display_connector import (
    DISPLAY_CONTACT_COUNT,
    DISPLAY_CONTACT_PITCH_MM,
)
from shared.electronics.display_connector import DisplayConnectorPin

BODY_MM = DISPLAY_CONNECTOR.require_body_mm()
MASK_MARGIN_MM = 0.05

CONTACT_WIDTH_MM = 0.30
CONTACT_LENGTH_MM = 0.80
# The contact feet leave the housing on the lever side, away from the mouth.
CONTACT_Y_MM = 2.0
# Both makers draw the stencil on their land drawing: 0.1 mm thick, with openings that begin
# at the outer ends of the contact lands. The tabs are open over their whole land.
PASTE_WIDTH_MM = 0.25
PASTE_LENGTH_MM = 0.65
CONTACT_PASTE = PasteOpening(
    Point(0, (CONTACT_LENGTH_MM - PASTE_LENGTH_MM) / 2), PASTE_WIDTH_MM, PASTE_LENGTH_MM
)

# Solder tabs beside the mouth: 10.10 mm between their inner edges and 10.90 mm between
# the outer ones. From the ends of the contact lands to the ends of the tabs are 3.30 mm.
TAB_WIDTH_MM = (10.90 - 10.10) / 2
TAB_LENGTH_MM = 0.80
TAB_X_MM = (10.90 + 10.10) / 4
TAB_Y_MM = CONTACT_Y_MM + CONTACT_LENGTH_MM / 2 - 3.30 + TAB_LENGTH_MM / 2

# The contact feet end 0.25 mm inside their lands and 3.20 mm behind the mouth.
MOUTH_Y_MM = CONTACT_Y_MM + CONTACT_LENGTH_MM / 2 - 0.25 - 3.20

# In line with a contact a via of 0.50 mm keeps 0.175 mm from the tracks of both neighbours.
# Its small hole leaves the ring of 0.15 mm that PCBWay asks for. A hole of 0.25 mm would
# need 0.55 mm of copper, which comes closer to these tracks than PCBWay regularly makes.
ESCAPE_TRACK_MM = 0.15
ESCAPE_GAP_MM = 0.16
ESCAPE_VIA_MM = 0.50
ESCAPE_VIA_DRILL_MM = 0.20
POWER_VIA_Y_MM = CONTACT_Y_MM + 1.10
TAB_VIA_X_MM = TAB_X_MM + 0.75
# The planned tracks change to the top side at most 8.1 mm behind the contacts.
ESCAPE_REACH_MM = 8.6


def _contact_x_mm(pin: DisplayConnectorPin) -> float:
    middle = (DISPLAY_CONTACT_COUNT + 1) / 2
    return (int(pin) - middle) * DISPLAY_CONTACT_PITCH_MM


def _tab(number: str, x_mm: float) -> Pad[DisplayConnectorPin]:
    """A tab holds the housing and shares the ground of contact 3."""
    return Pad(
        DisplayConnectorPin.GROUND,
        Point(x_mm, TAB_Y_MM),
        TAB_WIDTH_MM,
        TAB_LENGTH_MM,
        number=number,
        solder_mask_margin_mm=MASK_MARGIN_MM,
    )


def _power_escapes() -> tuple[PackagePath, ...]:
    """Straight ways from the supply, the ground and the tabs to the inner planes.

    An automatic stub would run along the row of contacts and touch the next one.
    """
    contacts = tuple(
        PackagePath(
            pin,
            (
                Point(_contact_x_mm(pin), CONTACT_Y_MM),
                Point(_contact_x_mm(pin), POWER_VIA_Y_MM),
            ),
            CONTACT_WIDTH_MM,
            via=True,
        )
        for pin in (DisplayConnectorPin.THREE_VOLTS_THREE, DisplayConnectorPin.GROUND)
    )
    tabs = tuple(
        PackagePath(
            DisplayConnectorPin.GROUND,
            (
                Point(side * TAB_X_MM, TAB_Y_MM),
                Point(side * TAB_VIA_X_MM, TAB_Y_MM),
            ),
            CONTACT_WIDTH_MM,
            via=True,
        )
        for side in (-1, 1)
    )
    return contacts + tabs


DISPLAY_CONNECTOR_DEFINITION = ComponentDefinition(
    product=Product(
        key=DISPLAY_CONNECTOR.key,
        manufacturer=DISPLAY_CONNECTOR.manufacturer,
        part_number=DISPLAY_CONNECTOR.mpn,
        package=DISPLAY_CONNECTOR.package,
        body_mm=BODY_MM,
        datasheet=DISPLAY_CONNECTOR.datasheet,
        description=DISPLAY_CONNECTOR.description,
    ),
    pin_type=DisplayConnectorPin,
    courtyard=Courtyard(11.65, 5.5),
    land_pattern=LandPattern(
        DisplayConnectorPin,
        (
            _tab("MP1", -TAB_X_MM),
            _tab("MP2", TAB_X_MM),
            *(
                Pad(
                    pin,
                    Point(_contact_x_mm(pin), CONTACT_Y_MM),
                    CONTACT_WIDTH_MM,
                    CONTACT_LENGTH_MM,
                    solder_mask_margin_mm=MASK_MARGIN_MM,
                    paste_openings=(CONTACT_PASTE,),
                )
                for pin in DisplayConnectorPin
            ),
        ),
    ),
    routing=PackageRouting(paths=_power_escapes()),
    # The closed housing fills only the front part of the depth that is kept free.
    model_3d=Model3D(
        (Solid3D("Body", BODY_MM, (0.0, MOUTH_Y_MM + BODY_MM[1] / 2, BODY_MM[2] / 2)),)
    ),
    markings=PackageMarkings(
        pin_one=Point(-6.0, CONTACT_Y_MM), reference_at=Point(-7.2, 0.6)
    ),
    pin_roles=dict.fromkeys(DisplayConnectorPin, PinRole.PASSIVE),
)

CARD_UNUSED = NoConnect("the module pulls its SD card select up; the card is not used")
CONTACT_UNUSED = NoConnect("the screen module leaves this cable contact open")


class DisplayConnector18Pin(BoardComponent[DisplayConnectorPin]):
    """The screen and touch cable, with contacts named by their signal."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        three_volts_three: Net | NoConnect,
        backlight: Net | NoConnect,
        ground: Net | NoConnect,
        clock: Net | NoConnect,
        data_to_display: Net | NoConnect,
        data_from_display: Net | NoConnect,
        data_or_command: Net | NoConnect,
        display_reset_n: Net | NoConnect,
        display_select_n: Net | NoConnect,
        touch_reset_n: Net | NoConnect,
        touch_clock: Net | NoConnect,
        touch_data: Net | NoConnect,
        touch_interrupt_n: Net | NoConnect,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=DISPLAY_CONNECTOR_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                DisplayConnectorPin.THREE_VOLTS_THREE: three_volts_three,
                DisplayConnectorPin.BACKLIGHT: backlight,
                DisplayConnectorPin.GROUND: ground,
                DisplayConnectorPin.CLOCK: clock,
                DisplayConnectorPin.DATA_TO_DISPLAY: data_to_display,
                DisplayConnectorPin.DATA_FROM_DISPLAY: data_from_display,
                DisplayConnectorPin.DATA_OR_COMMAND: data_or_command,
                DisplayConnectorPin.DISPLAY_RESET_N: display_reset_n,
                DisplayConnectorPin.DISPLAY_SELECT_N: display_select_n,
                DisplayConnectorPin.CARD_SELECT_N: CARD_UNUSED,
                DisplayConnectorPin.UNUSED_11: CONTACT_UNUSED,
                DisplayConnectorPin.TOUCH_RESET_N: touch_reset_n,
                DisplayConnectorPin.TOUCH_CLOCK: touch_clock,
                DisplayConnectorPin.TOUCH_DATA: touch_data,
                DisplayConnectorPin.TOUCH_INTERRUPT_N: touch_interrupt_n,
                DisplayConnectorPin.UNUSED_16: CONTACT_UNUSED,
                DisplayConnectorPin.UNUSED_17: CONTACT_UNUSED,
                DisplayConnectorPin.UNUSED_18: CONTACT_UNUSED,
            },
        )

    def escape_area(self, name: str = "Display connector") -> RuleArea:
        """The board area in which copper may be as fine as the contacts demand.

        It spans the lands, the tab vias and the way to the first layer change. Declare
        it after any larger area around it: in KiCad the last matching rule wins.
        """
        side_mm = TAB_VIA_X_MM + ESCAPE_VIA_MM / 2 + 0.25
        front_mm = TAB_Y_MM - TAB_LENGTH_MM / 2 - 0.25
        corners = tuple(
            self.local_point(x_mm, y_mm)
            for x_mm in (-side_mm, side_mm)
            for y_mm in (front_mm, CONTACT_Y_MM + ESCAPE_REACH_MM)
        )
        return RuleArea(
            name,
            (
                min(corner.x_mm for corner in corners),
                min(corner.y_mm for corner in corners),
                max(corner.x_mm for corner in corners),
                max(corner.y_mm for corner in corners),
            ),
            ESCAPE_TRACK_MM,
            ESCAPE_GAP_MM,
            ESCAPE_VIA_MM,
            ESCAPE_VIA_DRILL_MM,
        )
