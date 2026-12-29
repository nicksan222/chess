"""16-contact USB-C power socket (Korean Hroparts TYPE-C-31-M-12).

Lands follow HRO drawing TYPE-C-31-M-12, sheet 1, revision A, "Recommend P.C.B layout
(component side)", tolerance +-0.05 mm. GCT USB4105-GF-A fits them too (drawing USB4105,
sheet 1, revision B). Package axes are those of the drawings: seen from the component
side, mouth towards -Y, contact A1 towards -X, origin in the middle of the body.
"""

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
    Pad,
    PadKind,
    PadShape,
    PinRole,
    Placement,
    Point,
    Product,
)
from shared.components import USB_C_RECEPTACLE
from shared.components.usb_c_receptacle import USB_C_EDGE_OVERHANG_MM
from shared.electronics.usb_c_receptacle import UsbCReceptaclePin

BODY_MM = USB_C_RECEPTACLE.require_body_mm()
MASK_MARGIN_MM = 0.05

# The drawing measures the lands from two plastic pegs, 6.28 mm behind the body's front.
PEG_X_MM = 5.78 / 2
PEG_Y_MM = 6.28 - BODY_MM[1] / 2
PEG_HOLE_MM = 0.60

CONTACT_FRONT_Y_MM = PEG_Y_MM + 0.50
CONTACT_REAR_Y_MM = PEG_Y_MM + 1.64
# At full length the wide lands pass a peg hole at 0.20 mm, but the board keeps 0.25 mm
# between holes and copper. The trim is as large as the drawing's own tolerance. KiCad
# does not compare lands and holes of one footprint, so the test measures the distance.
WIDE_CONTACT_TRIM_MM = 0.05

SHELL_X_MM = 8.65 / 2
REAR_SHELL_Y_MM = CONTACT_FRONT_Y_MM
FRONT_SHELL_Y_MM = CONTACT_FRONT_Y_MM - 4.18
SHELL_SLOT_WIDTH_MM = 0.60
# HRO draws rings of 0.15 mm and GCT 0.20 mm. PCBWay regularly makes 10 mil round the hole
# of a part, and more copper holds the shell better when a cable is pulled.
SHELL_RING_MM = 0.254

COURTYARD = Courtyard(10.26, 9.0)


def _contact(
    pin: UsbCReceptaclePin, x_mm: float, width_mm: float = 0.30
) -> Pad[UsbCReceptaclePin]:
    """A land of one signal contact."""
    return _land(pin, x_mm, width_mm, CONTACT_FRONT_Y_MM)


def _shared_contacts(
    first: UsbCReceptaclePin, second: UsbCReceptaclePin, x_mm: float
) -> tuple[Pad[UsbCReceptaclePin], ...]:
    """Two contacts, one of each row, that are soldered to the same wide land."""
    front_mm = CONTACT_FRONT_Y_MM + WIDE_CONTACT_TRIM_MM
    return tuple(_land(pin, x_mm, 0.60, front_mm) for pin in (first, second))


def _land(
    pin: UsbCReceptaclePin, x_mm: float, width_mm: float, front_mm: float
) -> Pad[UsbCReceptaclePin]:
    return Pad(
        pin,
        Point(x_mm, (front_mm + CONTACT_REAR_Y_MM) / 2),
        width_mm,
        CONTACT_REAR_Y_MM - front_mm,
        solder_mask_margin_mm=MASK_MARGIN_MM,
    )


def _shell_leg(
    number: str, x_mm: float, y_mm: float, slot_length_mm: float
) -> Pad[UsbCReceptaclePin]:
    """A plated slot through the board, which takes the pull of the cable."""
    return Pad(
        UsbCReceptaclePin.SHELL,
        Point(x_mm, y_mm),
        SHELL_SLOT_WIDTH_MM + 2 * SHELL_RING_MM,
        slot_length_mm + 2 * SHELL_RING_MM,
        PadKind.THROUGH_HOLE,
        PadShape.OVAL,
        number=number,
        slot_mm=(SHELL_SLOT_WIDTH_MM, slot_length_mm),
        solder_mask_margin_mm=MASK_MARGIN_MM,
    )


def _peg(number: str, x_mm: float) -> Pad[UsbCReceptaclePin]:
    """A bare hole for a plastic peg of 0.50 mm."""
    return Pad(
        UsbCReceptaclePin.SHELL,
        Point(x_mm, PEG_Y_MM),
        PEG_HOLE_MM,
        PEG_HOLE_MM,
        PadKind.THROUGH_HOLE,
        PadShape.CIRCLE,
        PEG_HOLE_MM,
        number,
        plated=False,
    )


def _ground_joins() -> tuple[PackagePath, ...]:
    """Lead each ground land sideways into the plated shell slot next to it.

    The slots reach every ground plane, so the lands need no vias of their own. The two
    contacts of a land each lay one track, side by side, over the full land.
    """
    return tuple(
        PackagePath(
            pin,
            (Point(side * 3.20, y_mm), Point(side * SHELL_X_MM, y_mm)),
            width_mm=0.50,
        )
        for side, pins in (
            (-1, (UsbCReceptaclePin.GROUND_A1, UsbCReceptaclePin.GROUND_B12)),
            (1, (UsbCReceptaclePin.GROUND_B1, UsbCReceptaclePin.GROUND_A12)),
        )
        for pin, y_mm in zip(pins, (3.45, 3.95), strict=True)
    )


USB_C_RECEPTACLE_DEFINITION = ComponentDefinition(
    product=Product(
        key=USB_C_RECEPTACLE.key,
        manufacturer=USB_C_RECEPTACLE.manufacturer,
        part_number=USB_C_RECEPTACLE.mpn,
        package=USB_C_RECEPTACLE.package,
        body_mm=BODY_MM,
        datasheet=USB_C_RECEPTACLE.datasheet,
        description=USB_C_RECEPTACLE.description,
    ),
    pin_type=UsbCReceptaclePin,
    courtyard=COURTYARD,
    # The body stands past the board edge by the shared overhang. The courtyard is centred
    # on the body and reaches further back than forward, so its front passes further out.
    edge_overhang_mm=COURTYARD.height_mm / 2 - BODY_MM[1] / 2 + USB_C_EDGE_OVERHANG_MM,
    land_pattern=LandPattern(
        UsbCReceptaclePin,
        (
            *_shared_contacts(
                UsbCReceptaclePin.GROUND_A1, UsbCReceptaclePin.GROUND_B12, -3.20
            ),
            *_shared_contacts(
                UsbCReceptaclePin.VBUS_A4, UsbCReceptaclePin.VBUS_B9, -2.40
            ),
            _contact(UsbCReceptaclePin.SIDE_BAND_2, -1.75),
            _contact(UsbCReceptaclePin.CC1, -1.25),
            _contact(UsbCReceptaclePin.DATA_NEGATIVE_B7, -0.75),
            _contact(UsbCReceptaclePin.DATA_POSITIVE_A6, -0.25),
            _contact(UsbCReceptaclePin.DATA_NEGATIVE_A7, 0.25),
            _contact(UsbCReceptaclePin.DATA_POSITIVE_B6, 0.75),
            _contact(UsbCReceptaclePin.SIDE_BAND_1, 1.25),
            _contact(UsbCReceptaclePin.CC2, 1.75),
            *_shared_contacts(
                UsbCReceptaclePin.VBUS_B4, UsbCReceptaclePin.VBUS_A9, 2.40
            ),
            *_shared_contacts(
                UsbCReceptaclePin.GROUND_B1, UsbCReceptaclePin.GROUND_A12, 3.20
            ),
            _shell_leg("SH1", -SHELL_X_MM, REAR_SHELL_Y_MM, 1.70),
            _shell_leg("SH2", SHELL_X_MM, REAR_SHELL_Y_MM, 1.70),
            _shell_leg("SH3", -SHELL_X_MM, FRONT_SHELL_Y_MM, 1.40),
            _shell_leg("SH4", SHELL_X_MM, FRONT_SHELL_Y_MM, 1.40),
            _peg("PEG1", -PEG_X_MM),
            _peg("PEG2", PEG_X_MM),
        ),
    ),
    # The lands stand 0.20 mm apart, closer than the board's usual gap.
    routing=PackageRouting(
        paths=_ground_joins(), clearance=PackageClearance(0.20, 0.20, 0.60)
    ),
    markings=PackageMarkings(pin_one=Point(-3.20, 4.80), reference_at=Point(0.0, 5.60)),
    pin_roles=dict.fromkeys(UsbCReceptaclePin, PinRole.PASSIVE),
)

DATA_UNUSED = NoConnect("the board takes power only; USB data is not wired")
SIDE_BAND_UNUSED = NoConnect("the board takes power only; no alternate mode")


class UsbCReceptacle16Pin(BoardComponent[UsbCReceptaclePin]):
    """The board's power input: supply, ground, shell and the two CC contacts."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        vbus: Net,
        ground: Net,
        shell: Net,
        cc1: Net,
        cc2: Net,
    ) -> None:
        if shell is not ground:
            raise ValueError(
                f"{reference}: the ground contacts are joined to the shell, "
                "so both need the same net"
            )
        if cc1 is cc2:
            raise ValueError(
                f"{reference}: each CC contact needs its own pull-down, "
                "or a marked cable delivers no power"
            )
        super().__init__(
            registry=registry,
            reference=reference,
            definition=USB_C_RECEPTACLE_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                UsbCReceptaclePin.GROUND_A1: ground,
                UsbCReceptaclePin.VBUS_A4: vbus,
                UsbCReceptaclePin.CC1: cc1,
                UsbCReceptaclePin.DATA_POSITIVE_A6: DATA_UNUSED,
                UsbCReceptaclePin.DATA_NEGATIVE_A7: DATA_UNUSED,
                UsbCReceptaclePin.SIDE_BAND_1: SIDE_BAND_UNUSED,
                UsbCReceptaclePin.VBUS_A9: vbus,
                UsbCReceptaclePin.GROUND_A12: ground,
                UsbCReceptaclePin.GROUND_B1: ground,
                UsbCReceptaclePin.VBUS_B4: vbus,
                UsbCReceptaclePin.CC2: cc2,
                UsbCReceptaclePin.DATA_POSITIVE_B6: DATA_UNUSED,
                UsbCReceptaclePin.DATA_NEGATIVE_B7: DATA_UNUSED,
                UsbCReceptaclePin.SIDE_BAND_2: SIDE_BAND_UNUSED,
                UsbCReceptaclePin.VBUS_B9: vbus,
                UsbCReceptaclePin.GROUND_B12: ground,
                UsbCReceptaclePin.SHELL: shell,
            },
        )
