"""The header of the Raspberry Pi: the limits of its pins, and what each line is used for.

What no document of the maker states is an estimate and says so.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from shared.electronics.raspberry_pi_header import RaspberryPiHeaderPin
from shared.wiring import (
    HOST_DIRECTIONS,
    HOST_GPIO,
    PULLED_UP_AT_BOOT,
    Direction,
    HostSignal,
)

from .pins import Chip, Drive, Level, Pin, Pull, Range, Reads, within


@dataclass(frozen=True, slots=True)
class Processor:
    """The GPIO limits of one processor, and the models that carry it."""

    models: tuple[str, ...]
    reads: Reads
    drives_low: Drive
    drives_high: Drive
    pull_ohms: Range
    leakage_amps: float


# Raspberry Pi documentation, "GPIO on Raspberry Pi", voltage specifications. The same values
# are in table 3 of the Compute Module 3+ data sheet.
BCM2837 = Processor(
    (
        "Raspberry Pi 3 Model B",
        "Raspberry Pi 3 Model B+",
        "Raspberry Pi 3 Model A+",
        "Raspberry Pi Zero 2 WH",  # Its RP3A0 holds the same processor.
    ),
    Reads(Level(0.9), Level(1.6)),
    Drive(0.14, 2e-3),
    Drive(0.3, 2e-3),
    (50e3, 65e3),
    5e-6,
)
# Raspberry Pi 4 Model B data sheet, release 1.1, table 3, at the default strength of a pin.
BCM2711 = Processor(
    ("Raspberry Pi 4 Model B",),
    Reads(Level(0.8), Level(2.0)),
    Drive(0.4, 2e-3),
    Drive(0.4, 2e-3),
    (18e3, 73e3),
    10e-6,
)
PROCESSORS = (BCM2837, BCM2711)

# Compute Module 4 data sheet, table 3: 0.5 V above the 3.3 V supply. For the older processors
# no document gives a rating, so they are held to the same one.
_PI_SURVIVES = Level(0.5, of_supply=1)
# Raspberry Pi documentation, "GPIO on Raspberry Pi": at most 16 mA from one pin.
_PI_SURVIVES_AMPS = 16e-3
# Chosen: what may flow into a pin of a Pi without a supply, through the protection inside it.
# It is a fraction of what a pin drives, because no document has a limit.
_PI_ABSORBS_AMPS = 5e-3
# The Pi carries 1.8 kohm on GPIO 2 and 3. Their tolerance is an estimate.
_PI_BUS_PULL_UP = Pull(within(1.8e3, 0.05), within(1.8e3, 0.05))


@dataclass(frozen=True, slots=True)
class PiLine:
    """One GPIO on the header."""

    header_pin: str
    direction: Direction


_HEADER_PINS = {pin.gpio: pin.value for pin in RaspberryPiHeaderPin}
# Every line that the board uses, by GPIO number.
PI_LINES: Mapping[int, PiLine] = {
    gpio: PiLine(_HEADER_PINS[gpio], HOST_DIRECTIONS[signal])
    for signal, gpio in HOST_GPIO.items()
}
# BCM2835 peripherals, table 6-31, and BCM2711 peripherals, table 94: after a reset GPIO 0 to 8
# are pulled up and 9 to 27 down. The BCM2837 and the RP3A0 have no table of their own.
_LAST_GPIO_PULLED_UP = 8
# The boot settings pull the touch bus up. The firmware does so with the inputs that it opens
# itself: the touch interrupt and the LED fault.
PULLED_UP_BY_FIRMWARE = (HostSignal.TOUCH_INT_N, HostSignal.LED_FAULT_N)
_PULLED_UP_LATER = {
    HOST_GPIO[signal] for signal in (*PULLED_UP_AT_BOOT, *PULLED_UP_BY_FIRMWARE)
}


def raspberry_pi(processor: Processor, *, firmware_runs: bool) -> Chip:
    """The header of a Pi. Until the firmware runs, every pin is an input with a pull."""
    return Chip(
        "1",
        {
            line.header_pin: _pi_pin(
                processor, gpio, line.direction if firmware_runs else None
            )
            for gpio, line in PI_LINES.items()
        },
    )


def _pi_pin(processor: Processor, gpio: int, direction: Direction | None) -> Pin:
    pulled_up = gpio <= _LAST_GPIO_PULLED_UP or (
        direction is not None and gpio in _PULLED_UP_LATER
    )
    pull = Pull(processor.pull_ohms, processor.pull_ohms, up=pulled_up)
    return Pin(
        reads=processor.reads
        if direction in (Direction.INPUT, Direction.OPEN_DRAIN)
        else None,
        drives_low=processor.drives_low
        if direction in (Direction.OUTPUT, Direction.OPEN_DRAIN)
        else None,
        drives_high=processor.drives_high if direction is Direction.OUTPUT else None,
        pulls=(pull, _PI_BUS_PULL_UP) if gpio in (2, 3) else (pull,),
        leakage_amps=processor.leakage_amps,
        survives_volts=_PI_SURVIVES,
        survives_amps=_PI_SURVIVES_AMPS,
        absorbs_amps=_PI_ABSORBS_AMPS,
    )
