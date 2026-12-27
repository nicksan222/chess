"""TI SN74AHCT125DR: lifts the LED data and clock from 3.3 V to 5 V."""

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
from shared.components import AHCT125
from shared.electronics.ahct125 import Ahct125Pin

# TI SCLS264 p21, "Example board layout" D0014A, 4220718/A.
_LAND = DualRowLand(
    pad_length_mm=1.55, pad_width_mm=0.6, row_distance_mm=5.4, pin_pitch_mm=1.27
)

AHCT125_DEFINITION = ComponentDefinition(
    product=approved_product(AHCT125, length_along_y=True),
    pin_type=Ahct125Pin,
    courtyard=_LAND.courtyard(AHCT125.require_envelope_mm(), pins=14),
    # Stubs of four lengths keep the vias of a row apart and leave room for tracks.
    routing=PackageRouting(
        signal_axis=EscapeAxis.HORIZONTAL,
        signal_by_pin=tuple((str(pin), 2.0 + (int(pin) - 1) % 4) for pin in Ahct125Pin),
        power_mm=1.2,
        power_axis=EscapeAxis.HORIZONTAL,
    ),
    land_pattern=_LAND.pattern(Ahct125Pin),
    markings=PackageMarkings(pin_one=Point(-2.7, 4.7), reference_at=Point(0.5, 5.1)),
    pin_roles={
        Ahct125Pin.BUFFER_1_OUTPUT_ENABLE: PinRole.INPUT,
        Ahct125Pin.BUFFER_1_INPUT: PinRole.INPUT,
        Ahct125Pin.BUFFER_1_OUTPUT: PinRole.TRI_STATE,
        Ahct125Pin.BUFFER_2_OUTPUT_ENABLE: PinRole.INPUT,
        Ahct125Pin.BUFFER_2_INPUT: PinRole.INPUT,
        Ahct125Pin.BUFFER_2_OUTPUT: PinRole.TRI_STATE,
        Ahct125Pin.GROUND: PinRole.POWER_INPUT,
        Ahct125Pin.BUFFER_3_OUTPUT: PinRole.TRI_STATE,
        Ahct125Pin.BUFFER_3_INPUT: PinRole.INPUT,
        Ahct125Pin.BUFFER_3_OUTPUT_ENABLE: PinRole.INPUT,
        Ahct125Pin.BUFFER_4_OUTPUT: PinRole.TRI_STATE,
        Ahct125Pin.BUFFER_4_INPUT: PinRole.INPUT,
        Ahct125Pin.BUFFER_4_OUTPUT_ENABLE: PinRole.INPUT,
        Ahct125Pin.SUPPLY: PinRole.POWER_INPUT,
    },
)


class LogicLevelShifter4Channel(BoardComponent[Ahct125Pin]):
    """Place the buffer; a channel drives its output while its enable is low.

    An unused output may stay open. An unused input may not: it would float.
    """

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        buffer_1_output_enable: Net,
        buffer_1_input: Net,
        buffer_1_output: Net | NoConnect,
        buffer_2_output_enable: Net,
        buffer_2_input: Net,
        buffer_2_output: Net | NoConnect,
        ground: Net,
        buffer_3_output: Net | NoConnect,
        buffer_3_input: Net,
        buffer_3_output_enable: Net,
        buffer_4_output: Net | NoConnect,
        buffer_4_input: Net,
        buffer_4_output_enable: Net,
        supply: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=AHCT125_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                Ahct125Pin.BUFFER_1_OUTPUT_ENABLE: buffer_1_output_enable,
                Ahct125Pin.BUFFER_1_INPUT: buffer_1_input,
                Ahct125Pin.BUFFER_1_OUTPUT: buffer_1_output,
                Ahct125Pin.BUFFER_2_OUTPUT_ENABLE: buffer_2_output_enable,
                Ahct125Pin.BUFFER_2_INPUT: buffer_2_input,
                Ahct125Pin.BUFFER_2_OUTPUT: buffer_2_output,
                Ahct125Pin.GROUND: ground,
                Ahct125Pin.BUFFER_3_OUTPUT: buffer_3_output,
                Ahct125Pin.BUFFER_3_INPUT: buffer_3_input,
                Ahct125Pin.BUFFER_3_OUTPUT_ENABLE: buffer_3_output_enable,
                Ahct125Pin.BUFFER_4_OUTPUT: buffer_4_output,
                Ahct125Pin.BUFFER_4_INPUT: buffer_4_input,
                Ahct125Pin.BUFFER_4_OUTPUT_ENABLE: buffer_4_output_enable,
                Ahct125Pin.SUPPLY: supply,
            },
        )
