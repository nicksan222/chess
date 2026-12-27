"""Three plated holes for a serial console: ground, transmit and receive.

Nothing is fitted. For a look at the Pi's console, wires or a common 2.54 mm pin header
go into the holes. Package axes: seen from above, ground towards -X.
"""

from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    Courtyard,
    LandPattern,
    Net,
    NoConnect,
    PackageMarkings,
    Pad,
    PadKind,
    PadShape,
    PinRole,
    Placement,
    Point,
)
from shared.dimensions import UART_PAD_DIAMETER_MM, UART_PAD_PITCH_MM
from shared.electronics.small_connectors import UartPadPin

from .bare_copper import bare_copper_product, copper_discs

# The hole JST asks for around the same 0.64 mm square post (XH catalogue, page 1).
HOLE_MM = 1.00
_X_MM = {
    UartPadPin.GROUND: -UART_PAD_PITCH_MM,
    UartPadPin.PI_TRANSMIT: 0.0,
    UartPadPin.PI_RECEIVE: UART_PAD_PITCH_MM,
}

UART_PADS_DEFINITION = ComponentDefinition(
    product=bare_copper_product(
        "UART_PADS",
        "3 console pads",
        (2 * UART_PAD_PITCH_MM + UART_PAD_DIAMETER_MM, UART_PAD_DIAMETER_MM),
    ),
    bare_copper=True,
    pin_type=UartPadPin,
    courtyard=Courtyard(7.4, 2.3),
    land_pattern=LandPattern(
        UartPadPin,
        tuple(
            Pad(
                pin,
                Point(x_mm, 0.0),
                UART_PAD_DIAMETER_MM,
                UART_PAD_DIAMETER_MM,
                PadKind.THROUGH_HOLE,
                PadShape.RECTANGLE if pin is UartPadPin.GROUND else PadShape.CIRCLE,
                HOLE_MM,
                solder_mask_margin_mm=0.05,
                paste=False,
            )
            for pin, x_mm in _X_MM.items()
        ),
    ),
    model_3d=copper_discs(UART_PAD_DIAMETER_MM, tuple(_X_MM.values())),
    markings=PackageMarkings(pin_one=Point(-4.0, 0.0), reference_at=Point(0.0, 1.8)),
    pin_roles=dict.fromkeys(UartPadPin, PinRole.PASSIVE),
)


class UartPads3Pin(BoardComponent[UartPadPin]):
    """Console pads, named from the Pi's side: an adapter's receive wire goes to transmit."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        ground: Net | NoConnect,
        pi_transmit: Net | NoConnect,
        pi_receive: Net | NoConnect,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=UART_PADS_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                UartPadPin.GROUND: ground,
                UartPadPin.PI_TRANSMIT: pi_transmit,
                UartPadPin.PI_RECEIVE: pi_receive,
            },
        )
