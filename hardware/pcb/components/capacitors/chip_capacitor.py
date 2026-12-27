"""What the board's ceramic capacitors have in common: lands, pins and constructor.

Each capacitor has its own file with the approved product and its value. The land is
the one that the maker recommends for reflow soldering, so the three makers of the 0603
parts have three different ones.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import ClassVar

from pcb.components.approved_product import approved_product
from pcb.components.chip_land import ChipLand
from pcb.harness import BoardRegistry, ComponentDefinition, Net, PinRole, Placement
from pcb.harness.components.capacitor import Capacitor, CapacitorPin
from shared.components import CAP_10U, ComponentSpec
from shared.components.chips import CAPACITOR_0603

# Yageo "Surface-Mount Ceramic Multilayer Capacitors, General data" V.25 (2020-03-04),
# p11 Table 10, first 0603 row: C 0.8, D 0.9, B 0.7, each +-0.15.
# Fenghua MLCC sheet, printed p26, chip of 1.60 +-0.10 mm: B 0.60 to 0.70, C 0.60 to
# 0.80, A 0.60 to 0.80; the middle of each.
# Samsung "MLCC Product Manual", section 5-4, p34 of the 2025-08-21 specification sheet
# of CL31Y226MOK6PN: chip 1608 +-0.10 mm has b 0.71 to 0.81, c 0.80 to 0.90 and a 0.63
# to 0.73. The two 2012 parts are +-0.15 and +-0.20 mm; b 0.91 to 1.00, c 1.35 to 1.40
# and a 0.83 to 0.91 suit both.
_LANDS: Mapping[tuple[str, str], ChipLand] = MappingProxyType(
    {
        ("Yageo", CAPACITOR_0603.package): ChipLand(0.8, 0.9, 0.7),
        ("Fenghua", CAPACITOR_0603.package): ChipLand(0.65, 0.7, 0.7),
        ("Samsung Electro-Mechanics", CAPACITOR_0603.package): ChipLand(
            0.76, 0.85, 0.68
        ),
        ("Samsung Electro-Mechanics", CAP_10U.package): ChipLand(0.95, 1.38, 0.87),
    }
)


def chip_capacitor_definition(spec: ComponentSpec) -> ComponentDefinition[CapacitorPin]:
    """Describe an approved ceramic capacitor on the land that its maker recommends."""
    land = _LANDS.get((spec.manufacturer, spec.package))
    if land is None:
        raise ValueError(
            f"{spec.key}: no reviewed land for {spec.manufacturer} {spec.package}"
        )
    product = approved_product(spec)
    return ComponentDefinition(
        product=product,
        pin_type=CapacitorPin,
        courtyard=land.courtyard(product.body_mm),
        land_pattern=land.pattern(CapacitorPin.TERMINAL_A, CapacitorPin.TERMINAL_B),
        pin_roles=dict.fromkeys(CapacitorPin, PinRole.PASSIVE),
    )


class ChipCapacitor(Capacitor):
    """A capacitor whose class fixes the purchased part, its value and its rating."""

    DEFINITION: ClassVar[ComponentDefinition[CapacitorPin]]
    FARADS: ClassVar[float]
    RATED_VOLTS: ClassVar[float]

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
                CapacitorPin.TERMINAL_A: terminal_a,
                CapacitorPin.TERMINAL_B: terminal_b,
            },
            capacitance_farads=self.FARADS,
            rated_volts=self.RATED_VOLTS,
        )
