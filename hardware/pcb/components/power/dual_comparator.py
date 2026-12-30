"""TI LM393BIDR: two comparators that tell the input switch when to open.

An output pulls to ground while its plus input lies below its minus input, and lets go
otherwise. It never drives high.
"""

from pcb.components.approved_product import approved_product
from pcb.components.dual_row_land import DualRowLand
from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    EscapeAxis,
    Net,
    PackageMarkings,
    PackageRouting,
    PinRole,
    Placement,
    Point,
)
from shared.components import DUAL_COMPARATOR
from shared.electronics.dual_comparator import DualComparatorPin

# TI SLCS005AH, "Example board layout" D0008A, 4214825/C.
_LAND = DualRowLand(
    pad_length_mm=1.55, pad_width_mm=0.6, row_distance_mm=5.4, pin_pitch_mm=1.27
)

DUAL_COMPARATOR_DEFINITION = ComponentDefinition(
    product=approved_product(DUAL_COMPARATOR, length_along_y=True),
    pin_type=DualComparatorPin,
    courtyard=_LAND.courtyard(DUAL_COMPARATOR.require_envelope_mm(), pins=8),
    routing=PackageRouting(
        signal_axis=EscapeAxis.HORIZONTAL,
        power_mm=1.2,
        power_axis=EscapeAxis.HORIZONTAL,
    ),
    land_pattern=_LAND.pattern(DualComparatorPin),
    markings=PackageMarkings(pin_one=Point(-2.7, 2.8), reference_at=Point(1.85, 3.3)),
    pin_roles={
        DualComparatorPin.OUTPUT_1: PinRole.OPEN_DRAIN,
        DualComparatorPin.MINUS_1: PinRole.INPUT,
        DualComparatorPin.PLUS_1: PinRole.INPUT,
        DualComparatorPin.GROUND: PinRole.POWER_INPUT,
        DualComparatorPin.PLUS_2: PinRole.INPUT,
        DualComparatorPin.MINUS_2: PinRole.INPUT,
        DualComparatorPin.OUTPUT_2: PinRole.OPEN_DRAIN,
        DualComparatorPin.SUPPLY: PinRole.POWER_INPUT,
    },
)


class DualComparator(BoardComponent[DualComparatorPin]):
    """Place both comparators; each output needs something that pulls it up."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        output_1: Net,
        minus_1: Net,
        plus_1: Net,
        ground: Net,
        plus_2: Net,
        minus_2: Net,
        output_2: Net,
        supply: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=DUAL_COMPARATOR_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                DualComparatorPin.OUTPUT_1: output_1,
                DualComparatorPin.MINUS_1: minus_1,
                DualComparatorPin.PLUS_1: plus_1,
                DualComparatorPin.GROUND: ground,
                DualComparatorPin.PLUS_2: plus_2,
                DualComparatorPin.MINUS_2: minus_2,
                DualComparatorPin.OUTPUT_2: output_2,
                DualComparatorPin.SUPPLY: supply,
            },
        )
