"""ProTek SRV05-4-P-T7: four low-capacitance clamps for the lines of the touch panel.

Each line has one diode to the supply pin and one from ground, with a clamp between the
two. The supply pin may stay open: the clamp then holds it, and no line that rests at 5 V
feeds a supply. The land is always on the board; fitting the part is decided on the prototype.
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
    PackageRouting,
    PinRole,
    Placement,
    Point,
)
from shared.components import TOUCH_ESD_ARRAY
from shared.electronics.touch_esd_array import TouchEsdArrayPin

# One land for the approved part and its substitute. R+O SRV05-4 Rev 2.2, p3 "Suggested Pad
# Layout": J 0.60, K 0.90, X 0.95 and Y 2.30. The pads that ProTek draws (05150.R16, p6: A
# 0.70, E 1.00, C 0.95 and D 2.40) are 0.10 mm wider and reach 0.10 mm further out, but the
# leads of both parts are 2.60 to 3.00 mm over their tips and end inside the smaller pads.
# Both drawings have pin 1 at the lower left; here it is turned a quarter clockwise.
_LAND = DualRowLand(
    pad_length_mm=0.9, pad_width_mm=0.6, row_distance_mm=2.3, pin_pitch_mm=0.95
)

TOUCH_ESD_ARRAY_DEFINITION = ComponentDefinition(
    product=approved_product(TOUCH_ESD_ARRAY, length_along_y=True),
    pin_type=TouchEsdArrayPin,
    courtyard=_LAND.courtyard(TOUCH_ESD_ARRAY.require_envelope_mm(), pins=6),
    routing=PackageRouting(
        signal_axis=EscapeAxis.HORIZONTAL, power_axis=EscapeAxis.HORIZONTAL
    ),
    land_pattern=_LAND.pattern(TouchEsdArrayPin),
    # In front of the package, clear of the vias of its lines.
    markings=PackageMarkings(pin_one=Point(-1.25, 1.75), reference_at=Point(0, -3.35)),
    # Diodes only: nothing in it drives a line or takes supply current.
    pin_roles=dict.fromkeys(TouchEsdArrayPin, PinRole.PASSIVE),
)


class TouchEsdArray(BoardComponent[TouchEsdArrayPin]):
    """Place the array; its four lines are interchangeable."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        line_1: Net,
        line_2: Net,
        line_3: Net,
        line_4: Net,
        ground: Net,
        supply: Net | NoConnect,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=TOUCH_ESD_ARRAY_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                TouchEsdArrayPin.LINE_1: line_1,
                TouchEsdArrayPin.LINE_2: line_2,
                TouchEsdArrayPin.LINE_3: line_3,
                TouchEsdArrayPin.LINE_4: line_4,
                TouchEsdArrayPin.GROUND: ground,
                TouchEsdArrayPin.SUPPLY: supply,
            },
        )
