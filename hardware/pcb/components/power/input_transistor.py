"""Diodes DMP4015SSS: the switch between the USB input and ``+5V``.

It conducts while its gate lies some volts below its sources. A 20 V source that is plugged in
does not harm it: its gate stands 25 V and its drain 40 V, and the comparators keep it open.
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
from shared.components import INPUT_TRANSISTOR
from shared.electronics.input_transistor import InputTransistorPin

# AOS PO-00004 version L, "SO8 package outline", recommended land pattern. It is longer than the
# pads that Diodes and Vishay suggest, so the copper takes more of the heat.
_LAND = DualRowLand(
    pad_length_mm=2.2, pad_width_mm=0.8, row_distance_mm=5.74, pin_pitch_mm=1.27
)

SOURCES = (
    InputTransistorPin.SOURCE_1,
    InputTransistorPin.SOURCE_2,
    InputTransistorPin.SOURCE_3,
)
DRAINS = (
    InputTransistorPin.DRAIN_5,
    InputTransistorPin.DRAIN_6,
    InputTransistorPin.DRAIN_7,
    InputTransistorPin.DRAIN_8,
)

INPUT_TRANSISTOR_DEFINITION = ComponentDefinition(
    product=approved_product(INPUT_TRANSISTOR, length_along_y=True),
    pin_type=InputTransistorPin,
    courtyard=_LAND.courtyard(INPUT_TRANSISTOR.require_envelope_mm(), pins=8),
    routing=PackageRouting(
        signal_axis=EscapeAxis.HORIZONTAL,
        power_axis=EscapeAxis.HORIZONTAL,
        power_mm=1.8,
    ),
    # The copper of the board is the heat sink, so spokes at these pads would be in the way.
    land_pattern=_LAND.pattern(InputTransistorPin, whole_edge=SOURCES + DRAINS),
    markings=PackageMarkings(pin_one=Point(-2.9, 2.9), reference_at=Point(0.8, 3.4)),
    # The current runs from the sources to the drains: these need a supply, and those are one.
    pin_roles={
        **dict.fromkeys(SOURCES, PinRole.POWER_INPUT),
        InputTransistorPin.GATE: PinRole.PASSIVE,
        InputTransistorPin.DRAIN_5: PinRole.POWER_OUTPUT,
        **dict.fromkeys(DRAINS[1:], PinRole.PASSIVE),
    },
)


class InputTransistor(BoardComponent[InputTransistorPin]):
    """Place the transistor; the supply goes to its source."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        source: Net,
        gate: Net,
        drain: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=INPUT_TRANSISTOR_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                **dict.fromkeys(SOURCES, source),
                InputTransistorPin.GATE: gate,
                **dict.fromkeys(DRAINS, drain),
            },
        )
