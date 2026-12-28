"""One bare copper disc for a meter or oscilloscope probe.

It carries no part and gets no solder paste, so its face stays flat.
"""

from enum import StrEnum

from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    Courtyard,
    LandPattern,
    Net,
    PackageMarkings,
    Pad,
    PadShape,
    PinRole,
    Placement,
    Point,
)
from shared.dimensions import TEST_PAD_DIAMETER_MM

from .bare_copper import bare_copper_product, copper_discs


class CopperTestPadPin(StrEnum):
    """The disc is the pad's only contact."""

    PAD = "1"


COPPER_TEST_PAD_DEFINITION = ComponentDefinition(
    product=bare_copper_product(
        "COPPER_TEST_PAD", "test pad", (TEST_PAD_DIAMETER_MM, TEST_PAD_DIAMETER_MM)
    ),
    bare_copper=True,
    pin_type=CopperTestPadPin,
    courtyard=Courtyard(2.0, 2.0),
    land_pattern=LandPattern(
        CopperTestPadPin,
        (
            Pad(
                CopperTestPadPin.PAD,
                Point(0.0, 0.0),
                TEST_PAD_DIAMETER_MM,
                TEST_PAD_DIAMETER_MM,
                shape=PadShape.CIRCLE,
                solder_mask_margin_mm=0.05,
                paste=False,
            ),
        ),
    ),
    model_3d=copper_discs(TEST_PAD_DIAMETER_MM, (0.0,)),
    markings=PackageMarkings(reference_at=Point(0.0, 1.6)),
    pin_roles=dict.fromkeys(CopperTestPadPin, PinRole.PASSIVE),
)


class CopperTestPad(BoardComponent[CopperTestPadPin]):
    """A place to measure one net."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        net: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=COPPER_TEST_PAD_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={CopperTestPadPin.PAD: net},
        )
