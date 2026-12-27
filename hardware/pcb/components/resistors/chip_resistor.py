"""What the board's chip resistors have in common: lands, pins and constructor.

Each resistor has its own file with the approved product and its value. The land is the
one that the maker recommends, so two makers of the same size can have different ones.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import ClassVar

from pcb.components.approved_product import approved_product
from pcb.components.chip_land import ChipLand
from pcb.harness import BoardRegistry, ComponentDefinition, Net, PinRole, Placement
from pcb.harness.components.resistor import Resistor, ResistorPin
from shared.components import ComponentSpec
from shared.components.chips import RESISTOR_0603, RESISTOR_0805, RESISTOR_1206

# UNI-ROYAL chip resistor sheet V.9 (LCSC document f42da6c80a0747bae77c2f98f4e46d1d), p8
# section 11.3: gap A, pad length B, pad width C and overall length D. For 0603 it gives
# A 0.9, B 0.65, C 0.8 and D 2.1, each +-0.05. Those do not add up (0.9 + 2 x 0.65 is
# 2.2), so the gap is 0.85: D is then 2.15 and all four sizes are within tolerance.
# Yageo chip resistor mounting V.10 (2018-02-13), p4 Table 1.
_LANDS: Mapping[tuple[str, str], ChipLand] = MappingProxyType(
    {
        ("UNI-ROYAL", RESISTOR_0603.package): ChipLand(0.65, 0.8, 0.85),
        ("UNI-ROYAL", RESISTOR_0805.package): ChipLand(1.0, 1.3, 1.0),
        ("UNI-ROYAL", RESISTOR_1206.package): ChipLand(1.1, 1.6, 2.0),
        ("Yageo", RESISTOR_0603.package): ChipLand(0.9, 0.8, 0.8),
    }
)


def chip_resistor_definition(spec: ComponentSpec) -> ComponentDefinition[ResistorPin]:
    """Describe an approved resistor on the land that its maker recommends."""
    land = _LANDS.get((spec.manufacturer, spec.package))
    if land is None:
        raise ValueError(
            f"{spec.key}: no reviewed land for {spec.manufacturer} {spec.package}"
        )
    product = approved_product(spec)
    return ComponentDefinition(
        product=product,
        pin_type=ResistorPin,
        courtyard=land.courtyard(product.body_mm),
        land_pattern=land.pattern(ResistorPin.TERMINAL_A, ResistorPin.TERMINAL_B),
        pin_roles=dict.fromkeys(ResistorPin, PinRole.PASSIVE),
    )


class ChipResistor(Resistor):
    """A resistor whose class fixes the purchased part, its value and its tolerance."""

    DEFINITION: ClassVar[ComponentDefinition[ResistorPin]]
    OHMS: ClassVar[float]
    TOLERANCE_PERCENT: ClassVar[float]

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        terminal_a: Net,
        terminal_b: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=self.DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                ResistorPin.TERMINAL_A: terminal_a,
                ResistorPin.TERMINAL_B: terminal_b,
            },
            resistance_ohms=self.OHMS,
            tolerance_percent=self.TOLERANCE_PERCENT,
        )
