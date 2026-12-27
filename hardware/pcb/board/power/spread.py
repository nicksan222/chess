"""A quantity with its limits, and how limits pass through a calculation."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from itertools import product


@dataclass(frozen=True)
class Spread:
    """The smallest, typical and largest value of one quantity."""

    minimum: float
    typical: float
    maximum: float

    def __post_init__(self) -> None:
        values = (self.minimum, self.typical, self.maximum)
        if not all(map(math.isfinite, values)) or list(values) != sorted(values):
            raise ValueError(f"limits {values} must be finite and in rising order")

    @classmethod
    def within(cls, nominal: float, tolerance: float) -> Spread:
        """A nominal value that may be off by a fraction of itself, 0.01 for 1 %."""
        if not 0 <= tolerance < 1:
            raise ValueError("tolerance must be a fraction from 0 to 1")
        return cls(nominal * (1 - tolerance), nominal, nominal * (1 + tolerance))

    @classmethod
    def exactly(cls, value: float) -> Spread:
        """A value without a tolerance."""
        return cls(value, value, value)


def worst_case(quantity: Callable[..., float], *inputs: Spread) -> Spread:
    """The limits of a quantity over every combination of the limits of its inputs.

    This finds the true extremes only where the quantity rises or falls steadily with
    each input, as in the dividers and limits of this package.
    """
    corners = [
        quantity(*corner)
        for corner in product(*((limit.minimum, limit.maximum) for limit in inputs))
    ]
    typical = quantity(*(limit.typical for limit in inputs))
    return Spread(min(corners), typical, max(corners))


def total(*parts: Spread) -> Spread:
    """The limits of a sum, for example of capacitors side by side."""
    return Spread(
        sum(part.minimum for part in parts),
        sum(part.typical for part in parts),
        sum(part.maximum for part in parts),
    )
