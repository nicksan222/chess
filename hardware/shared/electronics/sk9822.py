"""Shared SK9822 pin semantics and chain direction.

Role: pin names for the 5050 LED. Data and clock flow in on pins 1-2 and out on pins 6-5 to
the next LED.

The constants below are the firmware-facing contract for the approved Opsco SK9822. Its sheet is
SK9822-001 Rev B/1 of 2025-08-13. That one leaves out the pulse times and the largest supply that
the LED survives, so those come from an older sheet of the same LED: SPC/SK9822 Rev 01 of 2016,
https://cdn-shop.adafruit.com/product-files/2343/SK9822_SHIJI.pdf. "Rev 01" names the older one,
a page alone the newer one.
"""

from enum import StrEnum

# Page 7, series data: a 32-bit start frame of zeros, then per LED "111" + 5-bit
# global brightness followed by three colour bytes, then an end frame of zeros:
# `end_frame_bits`. The sheet draws 32 ones there and does not say when an LED takes over
# its colours. Measurements of the SK9822 do: in the first clock after 32 zeros
# (https://cpldcpu.com/2016/12/13/sk9822-a-clone-of-the-apa102/). After ones, a frame
# would stay hidden until the next one starts. The APA102 shows its colours as soon as it
# has them and takes zeros as well.
# The colours go out as page 7 draws them, and Rev 01 page 4 as well. Page 3 lists
# the outputs of the chip as "RBG", and its sister SK9822-A takes red, blue, green, so the
# firmware treats the order as a setting; this is its default, to be confirmed by eye on
# the first LED.
FRAME_COLOUR_ORDER = ("blue", "green", "red")
START_FRAME_BITS = 32
BRIGHTNESS_LEVELS = 32  # 5-bit global brightness, page 7.
BLANK_LED_FRAME = bytes((0xE0, 0x00, 0x00, 0x00))  # "111" + brightness 0, all off.
# The least that the buffer in front of the chain works with (`components/ahct125.py`), and
# the lower end of the supply for which Rev 01 page 4 gives its times. The LED alone runs
# from 4.0 V to 5.3 V (page 6).
SUPPLY_MIN_VOLTS = 4.5
SUPPLY_RECOMMENDED_MAX_VOLTS = 5.3
# Rev 01 page 4, section 7. The table on page 5 has no number for it: "-0.3~VDD+0.3".
SUPPLY_ABSOLUTE_MAX_VOLTS = 5.5
# Page 6 gives a colour 17 mA as a typical value, page 9 18 mA at full brightness, and Rev 01
# page 4 at most 20 mA. The sister SK9822-A takes up to 21 mA (SK9822-A-000 Rev B/0, page 6):
# with that figure either LED fits. The 1 mA that each LED takes on its own is typical.
CHANNEL_AMPS_MAX = 0.021
STATIC_AMPS = 0.001
# The global brightness sets the height of the current pulses and the colour bytes only
# their width. All LEDs may pulse together, so the level that a player can choose has a limit.
PLAYER_BRIGHTNESS_MAX = 3
# Page 3 allows serial input up to 15 MHz, and Rev 01 page 4 asks for pulses of more than 30 ns
# and for data more than 10 ns ahead of the clock. The resistors in front of the buffer and the
# buffer itself make data late, so 8 MHz is the limit from the Pi to the first LED
# (`pcb/board/signals/clock_edges.py`). From LED to LED every link shortens the clock pulses by
# about 3 ns, so the whole chain is meant for the 2 MHz of the firmware
# (`pcb/board/signals/led_links.py`).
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
# Long enough for either switch that fits: `pcb/board/power/led_startup.py`.
LED_ENABLE_BLANKING_S = 0.025
LED_FAULT_MASK_S = 0.050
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
    """5050 package pins, SK9822-001 Rev B/1 page 4 (SDI CKI GND VDD CKO SDO)."""

    DATA_IN = "1"
    CLOCK_IN = "2"
    GROUND = "3"
    FIVE_VOLTS = "4"
    CLOCK_OUT = "5"
    DATA_OUT = "6"
