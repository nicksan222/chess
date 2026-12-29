"""Shared SK9822 pin semantics and chain direction.

Role: pin names for the 5050 LED. Data and clock flow in on pins 1-2 and out on pins 6-5 to
the next LED.

The constants below are the firmware-facing contract for the approved Opsco SK9822-A. The sheet
of the ordered part is SK9822-A-000 Rev B/0. It leaves out the clock and pulse times and the
absolute limits, so those come from the older sheet, SPC/SK9822-A Rev 01. A section sign without a
revision means the older one.
"""

from enum import StrEnum

# §11(1) series data: a 32-bit start frame of zeros, then per LED "111" + 5-bit
# global brightness followed by three colour bytes, then an end frame of zeros:
# `end_frame_bits`. The sheet draws 32 ones there and does not say when an LED takes over
# its colours. Measurements of the SK9822 do: in the first clock after 32 zeros
# (https://cpldcpu.com/2016/12/13/sk9822-a-clone-of-the-apa102/). After ones, a frame
# would stay hidden until the next one starts. The APA102 shows its colours as soon as it
# has them and takes zeros as well.
# The colours go out as in the sheet of the ordered LED, SK9822-A-000 Rev B/0 page 7. The
# older Rev 01 says green, red, blue, so the firmware treats the order as a setting; this
# is its default, to be confirmed by eye on the first LED.
FRAME_COLOUR_ORDER = ("red", "blue", "green")
START_FRAME_BITS = 32
BRIGHTNESS_LEVELS = 32  # 5-bit global brightness, §11(4).
BLANK_LED_FRAME = bytes((0xE0, 0x00, 0x00, 0x00))  # "111" + brightness 0, all off.
# §8 / §10: VDD +3.7..+5.5 V range, IC characterised at 4.5-5.5 V (the LED
# minimum this design holds). The sheet of the ordered part, SK9822-A-000 Rev B/0 §9
# (page 6), has neither figure, only 5.0 V typical and 5.3 V maximum.
SUPPLY_MIN_VOLTS = 4.5
SUPPLY_RECOMMENDED_MAX_VOLTS = 5.3
SUPPLY_ABSOLUTE_MAX_VOLTS = 5.5
# Rev B/0 §9: a colour takes 16 to 21 mA, at 25 C and 1 V across its driver. The 18 mA in
# the part name is no maximum. The 1 mA that each LED takes on its own is a typical value.
CHANNEL_AMPS_MAX = 0.021
STATIC_AMPS = 0.001
# The global brightness sets the height of the current pulses and the colour bytes only
# their width. All LEDs may pulse together, so the level that a player can choose has a limit.
PLAYER_BRIGHTNESS_MAX = 3
# §3 allows serial input up to 30 MHz, but §10 gives TCLKH/TCLKL only as 17 ns typical and
# TSETUP 10 ns max. The resistors in front of the buffer and the buffer itself make data late,
# so 8 MHz is the limit from the Pi to the first LED (`pcb/board/signals/clock_edges.py`).
# From LED to LED every link shortens the clock pulses by about 2 ns, so the whole chain is
# meant for the 2 MHz of the firmware (`pcb/board/signals/led_links.py`).
CLOCK_HZ_MAX = 8_000_000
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
# Most current one frame may ask for, over all 64 LEDs: a fifth below all white at 3/31
# brightness. With it the farthest LED keeps SUPPLY_MIN_VOLTS on the weakest supply
# (`pcb/board/power/supply.py`). The switch limit starts at 0.547 A (`components/res_43k.py`).
LED_FRAME_AMPS_MAX = 0.370
# The same while the Pi reports a low supply: a tenth below all white at 1/31.
WEAK_SUPPLY_FRAME_AMPS_MAX = 0.175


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
