"""Shared SK9822 pin semantics and chain direction.

Role: pin names for the 5050 LED plus which pins are chain inputs and outputs. Data and
clock flow in on pins 1-2 and out on pins 6-5 to the next LED.

The constants below are the firmware-facing contract for the approved Opsco SK9822-A
(SPC/SK9822-A Rev 01).
"""

from enum import StrEnum

from shared.components import SK9822
from shared.electronics.base import ElectronicComponent

# §11(1) series data: a 32-bit start frame of zeros, then per LED "111" + 5-bit
# global brightness followed by three colour bytes, then an end frame of zeros:
# `end_frame_bits`. The sheet draws 32 ones there and does not say when an LED takes over
# its colours. Measurements of the SK9822 do: in the first clock after 32 zeros
# (https://cpldcpu.com/2016/12/13/sk9822-a-clone-of-the-apa102/). After ones, a frame
# would stay hidden until the next one starts. The APA102 shows its colours as soon as it
# has them and takes zeros as well.
# This sheet sends green, red, blue. Makers of the same part number disagree about the
# order, so the firmware treats it as a setting; this is its default, to be confirmed
# by eye on the first LED.
FRAME_COLOUR_ORDER = ("green", "red", "blue")
START_FRAME_BITS = 32
BRIGHTNESS_LEVELS = 32  # 5-bit global brightness, §11(4).
BLANK_LED_FRAME = bytes((0xE0, 0x00, 0x00, 0x00))  # "111" + brightness 0, all off.
# §8 / §10: VDD +3.7..+5.5 V range, IC characterised at 4.5-5.5 V (the LED
# minimum this design holds), chip supply 5.0 V typical and 5.3 V maximum; IDD
# 1 mA static. Channel current: §10 says Imax 17 mA but the part name and §9 say
# "SK9822-A 18MA", so the conservative 18 mA is used.
SUPPLY_RECOMMENDED_MAX_VOLTS = 5.3
SUPPLY_ABSOLUTE_MAX_VOLTS = 5.5
CHANNEL_AMPS_MAX = 0.018
SUPPLY_MIN_VOLTS = 4.5
STATIC_AMPS = 0.001
# §3 allows serial input up to 30 MHz, but §10 gives TCLKH/TCLKL only as 17 ns
# typical and TSETUP 10 ns max: the board contract is derated to 10 MHz, where
# every link's data-to-clock skew leaves the setup time with margin.
CLOCK_HZ_MAX = 10_000_000
# Power sequence: the LED rail is off at boot, because the board's pull-down holds
# LED_EN low. The LED buffer runs from the same rail, so no sequence can drive the
# chain's inputs above its supply. Firmware must:
#   1. raise LED_EN and stream blank frames (start frame, 64 x BLANK_LED_FRAME, end
#      frame) for at least LED_ENABLE_BLANKING_S while the rail rises, then send real
#      frames;
#   2. ignore LED_FAULT_N for LED_FAULT_MASK_S after raising LED_EN: charging the bulk
#      capacitor holds the switch in its current limit;
#   3. to switch off: send a blank frame, then drop LED_EN.
# On exit or crash the kernel releases the line and the pull-down turns the rail off.
LED_ENABLE_BLANKING_S = 0.010
LED_FAULT_MASK_S = 0.020
# Most current one frame may ask for, over all 64 LEDs: 3/31 brightness, all white. The
# switch limit starts at 0.547 A (`components/res_43k.py`).
LED_FRAME_AMPS_MAX = 0.398


def end_frame_bits(led_count: int) -> int:
    """Zeros after the last LED that make the whole chain show the frame just sent.

    An LED needs 32 zeros and one clock more. Each LED passes the data on half a clock
    late, so the last one is (N - 1) / 2 clocks behind. The sum is rounded up to whole
    32-bit words, which the rest of the frame consists of too.
    """
    clocks = 32 + 1 + led_count // 2
    return -(-clocks // 32) * 32


class Sk9822Pin(StrEnum):
    """5050 package pins, Opsco SPC/SK9822-A Rev 01 §5 (SDI CKI GND VCC CKO SDO)."""

    DATA_IN = "1"
    CLOCK_IN = "2"
    GROUND = "3"
    FIVE_VOLTS = "4"
    CLOCK_OUT = "5"
    DATA_OUT = "6"


class Sk9822Component(ElectronicComponent[Sk9822Pin]):
    pin_type = Sk9822Pin
    specs = (SK9822,)

    @classmethod
    def input_pins(cls) -> frozenset[Sk9822Pin]:
        """Pins that receive data/clock from the previous LED (or the buffer)."""
        return frozenset((Sk9822Pin.DATA_IN, Sk9822Pin.CLOCK_IN))

    @classmethod
    def output_pins(cls) -> frozenset[Sk9822Pin]:
        """Pins that forward data/clock to the next LED (unused on the last one)."""
        return frozenset((Sk9822Pin.DATA_OUT, Sk9822Pin.CLOCK_OUT))
