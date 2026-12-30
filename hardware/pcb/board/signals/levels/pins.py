"""The words of the pin tables: what a pin drives, reads and survives."""

from dataclasses import dataclass

from pcb.board.power.spread import Spread

type Range = tuple[float, float]  # The smallest and the largest value.

# The strongest output that is assumed, so that no output counts as perfect.
_STRONGEST_OUTPUT_OHMS = 1.0


def within(nominal: float, tolerance: float) -> Range:
    """A nominal value that may be off by a fraction of itself, 0.01 for 1 %."""
    return nominal * (1 - tolerance), nominal * (1 + tolerance)


def ends(quantity: Spread) -> Range:
    """The limits of a quantity, without its typical value."""
    return quantity.minimum, quantity.maximum


@dataclass(frozen=True, slots=True)
class Level:
    """A voltage stated in volts, as a share of the chip's supply, or as their sum."""

    volts: float = 0.0
    of_supply: float = 0.0

    def at(self, supply_volts: float) -> float:
        return self.volts + self.of_supply * supply_volts


@dataclass(frozen=True, slots=True)
class Drive:
    """An output that loses at most ``volts`` towards its rail while it carries ``amps``.

    Close to its rail a CMOS output behaves like a resistor: less current, less loss.
    """

    volts: float
    amps: float

    @property
    def ohms(self) -> Range:
        return _STRONGEST_OUTPUT_OHMS, self.volts / self.amps


@dataclass(frozen=True, slots=True)
class Pull:
    """A resistor inside a part, to its own supply or to ground.

    Some parts change it with the level of the line, and some have it at one level only.
    """

    while_low: Range | None
    while_high: Range | None
    up: bool = True
    # The rail that it ends at, for a part with a second supply. Without its voltage, the rail
    # counts as ground.
    rail: str | None = None


@dataclass(frozen=True, slots=True)
class Reads:
    """An input reads low up to the first level and high from the second."""

    low_up_to: Level
    high_from: Level

    def at(self, supply_volts: float) -> Range:
        return self.low_up_to.at(supply_volts), self.high_from.at(supply_volts)


@dataclass(frozen=True, slots=True, kw_only=True)
class Pin:
    """One signal pin. What a table leaves out, the pin does not have."""

    reads: Reads | None = None
    drives_low: Drive | None = None
    drives_high: Drive | None = None  # An open-drain output has none.
    pulls: tuple[Pull, ...] = ()
    leakage_amps: float = 0.0  # At most, in either direction.
    # Absolute maximum ratings. Nothing on the board is below ground while it is at rest, so
    # the lower voltage rating is left out.
    survives_volts: Level | None = None
    survives_amps: float | None = None
    # Without its supply a pin survives a higher voltage too, as long as the resistors of the
    # line let no more than this current into its protection.
    absorbs_amps: float | None = None


@dataclass(frozen=True, slots=True)
class LevelShifter:
    """An N-channel MOSFET between two sides of a line, by pin number.

    It joins them while one side pulls the other low, and keeps the higher voltage of the
    drain from the source otherwise.
    """

    gate: str
    source: str
    drain: str
    # It may conduct from here on, the lowest of its kind.
    threshold_volts: float
    ohms: Range


@dataclass(frozen=True, slots=True)
class Chip:
    """The signal pins of a part by pin number, and the pin that its supply enters."""

    supply_pin: str
    pins: dict[str, Pin]
