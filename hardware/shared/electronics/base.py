"""KiCad-independent electronic component and connection behavior.

A component's datasheet identity and pin semantics are useful to PCB, CAD, test,
and firmware tooling.  They live here; domain adapters subclass these definitions
instead of copying pin numbers or constructing anonymous endpoint tuples.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Generic, NamedTuple, Protocol, TypeVar

from shared.components import ComponentSpec

PinType = TypeVar("PinType", bound=StrEnum)
EndpointPinType_co = TypeVar("EndpointPinType_co", bound=str, covariant=True)


class Endpoint(NamedTuple, Generic[EndpointPinType_co]):  # noqa: UP046
    """A component reference paired with one semantic datasheet pin."""

    reference: str
    pin: EndpointPinType_co


class BoundPin(Protocol):
    """A component pin bound to a concrete reference."""

    @property
    def endpoint(self) -> Endpoint[str]:
        """The (reference, pin) pair this pin stands for."""
        ...


class EndpointResolver(Protocol):
    """Non-generic view used to store heterogeneous component models safely."""

    reference: str

    @property
    def pins(self) -> tuple[BoundPin, ...]:
        """Every pin of the component, bound to its reference."""
        ...

    def supports_part_key(self, part_key: str) -> bool:
        """True if this model is the right pin model for the product `part_key`."""
        ...

    def resolve_endpoint(self, number: str) -> Endpoint[str]:
        """The endpoint for a serialized pin number; raises KeyError if there is no such pin."""
        ...

    def bind_pin(self, number: str) -> BoundPin:
        """Bind a serialized pin number to this component (validated at the input boundary)."""
        ...


@dataclass(frozen=True)
class ComponentPin(Generic[PinType]):  # noqa: UP046
    """One semantic pin bound to a concrete component instance."""

    component: ElectronicComponent[PinType]
    definition: PinType

    @property
    def endpoint(self) -> Endpoint[PinType]:
        """The (reference, pin) pair for this component's pin."""
        return Endpoint(self.component.reference, self.definition)


class ComponentReference(StrEnum):
    """Semantic identities for individually addressed board components."""

    # Connectors
    HOST_GPIO_HEADER = "J1"
    DISPLAY_CONNECTOR = "J5"
    POWER_INPUT = "J6"
    ROCKER_HEADER = "J7"
    UART_PADS = "J8"
    # USB-C input and eFuse
    INPUT_TVS = "D1"
    INPUT_EFUSE = "U74"
    INPUT_CAPACITOR = "C141"
    INPUT_BYPASS = "C153"
    CC1_PULL_DOWN = "R20"
    CC2_PULL_DOWN = "R21"
    EFUSE_CURRENT_LIMIT = "R3"
    EFUSE_SLEW_RATE = "C142"
    EFUSE_OVERLOAD_TIMER = "C143"
    EFUSE_OVERVOLTAGE_FILTER = "C144"
    EFUSE_OVERVOLTAGE_TOP = "R4"
    EFUSE_OVERVOLTAGE_BOTTOM = "R5"
    EFUSE_ENABLE_TOP = "R6"
    EFUSE_ENABLE_BOTTOM = "R7"
    EFUSE_ENABLE_FILTER = "C154"
    EFUSE_FAULT_PULL_UP = "R24"
    EFUSE_OUTPUT_1 = "C2"
    EFUSE_OUTPUT_2 = "C147"
    EFUSE_OUTPUT_3 = "C148"
    FIVE_VOLT_BULK = "C1"
    # Power rocker
    ROCKER_SERIES = "R19"
    ROCKER_LOAD = "R8"
    # LED supply switch
    LED_SWITCH = "U76"
    LED_SWITCH_INPUT = "C149"
    LED_SWITCH_OUTPUT = "C150"
    LED_SWITCH_LIMIT = "R22"
    LED_ENABLE_SERIES = "R13"
    LED_ENABLE_PULL_DOWN = "R14"
    LED_FAULT_PULL_UP = "R23"
    LED_BULK = "C140"
    # LED data and clock
    LED_LEVEL_SHIFTER = "U5"
    LED_LEVEL_SHIFTER_BYPASS = "C7"
    LED_DATA_HOST_SERIES = "R29"
    LED_CLOCK_HOST_SERIES = "R28"
    LED_DATA_PULL_DOWN = "R17"
    LED_CLOCK_PULL_DOWN = "R18"
    LED_DATA_TERMINATION = "R9"
    LED_CLOCK_TERMINATION = "R25"
    # Screen and touch
    DISPLAY_CLOCK_SERIES = "R26"
    DISPLAY_DATA_SERIES = "R27"
    DISPLAY_SUPPLY = "C151"
    DISPLAY_BYPASS = "C152"
    BACKLIGHT_PULL_DOWN = "R30"
    TOUCH_SDA_PULL_UP = "R31"
    TOUCH_SCL_PULL_UP = "R32"
    TOUCH_ESD = "U77"


# References that no part may use, so an old drawing or repair note never points at a
# different part.
RETIRED_REFERENCES = frozenset(
    {
        *("J2", "J3", "J4", "F1", "Q1", "Q2", "U75"),
        *("R1", "R2", "R15", "R16", "C145", "C146"),
        *(f"SW{number}" for number in range(1, 14)),
        *(f"TP{number}" for number in range(1, 8)),
    }
)


class ElectronicComponent(Generic[PinType]):  # noqa: UP046
    """Shared base for an exact component family and its typed pinout."""

    pin_type: type[PinType]
    specs: tuple[ComponentSpec, ...]

    def __init__(self, reference: str) -> None:
        if not reference:
            raise ValueError("component reference must not be empty")
        if not self.specs:
            raise TypeError(
                f"{type(self).__name__} must own an approved component spec"
            )
        self.reference = reference

    @classmethod
    def supports_part_key(cls, part_key: str) -> bool:
        """True if one of the model's approved products has this key (`PcbPart` uses it to reject a wrong pin model)."""
        return any(spec.key == part_key for spec in cls.specs)

    def get_pins(self) -> tuple[PinType, ...]:
        """All pins of the component's pin enum, in declaration order."""
        return tuple(self.pin_type)

    def get_pin(self, pin: PinType) -> PinType:
        """Return `pin` after checking it belongs to this component's enum (so a pin of another part cannot be used by mistake)."""
        if not isinstance(pin, self.pin_type):
            raise TypeError(
                f"{self.reference} expects {self.pin_type.__name__}, "
                f"not {type(pin).__name__}"
            )
        return pin

    def get_pin_by_number(self, number: str) -> PinType:
        """The enum pin for a serialized number (e.g. from a netlist); raises KeyError if there is none."""
        try:
            return self.pin_type(number)
        except ValueError as error:
            raise KeyError(f"{self.reference} has no logical pin {number!r}") from error

    def pin(self, pin: PinType) -> ComponentPin[PinType]:
        """Bind a typed pin to this component's reference, for use in `connect()`."""
        return ComponentPin(self, self.get_pin(pin))

    def bind_pin(self, number: str) -> ComponentPin[PinType]:
        """Bind a serialized pin only at the validated input boundary."""
        return self.pin(self.get_pin_by_number(number))

    @property
    def pins(self) -> tuple[ComponentPin[PinType], ...]:
        """Every pin bound to this component."""
        return tuple(self.pin(pin) for pin in self.get_pins())

    def endpoint(self, pin: PinType) -> Endpoint[PinType]:
        """The (reference, pin) endpoint of a typed pin."""
        return self.pin(pin).endpoint

    def resolve_endpoint(self, number: str) -> Endpoint[PinType]:
        """The endpoint for a serialized pin number."""
        return self.endpoint(self.get_pin_by_number(number))
