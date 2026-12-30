"""Validated identity, body and sourcing of one approved product.

Role: the single record of what may be purchased/placed. `ComponentSpec` holds the
exact manufacturer part number (MPN), package label, body size, datasheet link and the
shops it was seen in; PCB parts and the BOM look products up by `key` (CAD takes bodies
via `shared/dimensions`) instead of copying these facts. A render or a clean DRC never
authorizes substituting a part: changing a product means editing its file here and
re-validating footprints.
"""

from dataclasses import dataclass, field

from shared.sourcing import Sourcing


@dataclass(frozen=True, slots=True)
class HardToSwap:
    """Why no part of another maker simply fits, and what to do when this one is gone."""

    why: str
    instead: str

    def __post_init__(self) -> None:
        """Refuse half an answer."""
        if not self.why.strip() or not self.instead.strip():
            raise ValueError("say why the part is hard to swap and what to do instead")


@dataclass(frozen=True)
class ComponentSpec:
    """Approved-part identity, nominal body, largest envelope and sourcing."""

    key: str  # Stable internal identifier, e.g. "HALL_SENSOR"; never an MPN.
    description: str
    package: str  # Label that the PCB footprint's Package field must equal.
    manufacturer: str
    mpn: str
    body_mm: tuple[float, float, float] | None = None  # Nominal L x W x H, mm.
    datasheet: str = ""
    # How the shop sells it when that is not by the piece, e.g. "bag of 100".
    purchase_unit: str = "each"
    sourcing: Sourcing = field(kw_only=True)
    # Largest X x Y x height the maker may ship, over the leads, with X and Y as in the
    # land pattern before rotation: two-terminal parts lie along X with pin 1 at -X, and
    # packages with two pin rows have them at -X and +X with pin 1 at the upper left.
    # Clearance checks use this; body_mm is what drawings and labels quote.
    envelope_mm: tuple[float, float, float] | None = field(default=None, kw_only=True)
    # Only for a part that breaks the rule of `shared/swapping.py`.
    hard_to_swap: HardToSwap | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        """Keep invalid purchasing and envelope data out of every domain."""
        for field_name in ("key", "description", "package", "manufacturer", "mpn"):
            if not getattr(self, field_name):
                raise ValueError(f"component {field_name} must not be empty")
        for name, size in (("body", self.body_mm), ("envelope", self.envelope_mm)):
            if size is not None and any(axis <= 0.0 for axis in size):
                raise ValueError(f"{self.key}: {name} dimensions must be positive")

    def require_body_mm(self) -> tuple[float, float, float]:
        """Return the nominal body, failing clearly when geometry is unspecified."""
        if self.body_mm is None:
            raise ValueError(f"{self.key} has no body dimensions")
        return self.body_mm

    def require_envelope_mm(self) -> tuple[float, float, float]:
        """Return the largest envelope, failing clearly when none is recorded."""
        if self.envelope_mm is None:
            raise ValueError(f"{self.key} has no envelope dimensions")
        return self.envelope_mm


# Defining one exact, purchasable component is constructing its spec; the short
# name keeps the component tables readable and takes the same fields.
part = ComponentSpec
