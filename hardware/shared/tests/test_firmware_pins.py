"""The handwritten firmware pin declarations must match the shared header map.

Both sides are written by hand. Each firmware field names its net in the line above the
declaration, so the comparison goes by net: moving a pin on one side alone fails here.
"""

import re
import unittest
from pathlib import Path

from shared.wiring import HOST_GPIO

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "apps/firmware/src/hardware/pins.rs"

# A field: `/// Net `LED_EN`. ...`, more comment lines, then `pub enable: Pin<26, Output>,`.
_FIELD = re.compile(
    r"^\s*/// Net `(?P<net>\w+)`.*\n"
    r"(?:\s*///.*\n)*"
    r"\s*pub \w+: Pin<(?P<gpio>\d+), \w+>,",
    re.MULTILINE,
)
_DECLARATION = re.compile(r"^\s*pub \w+: Pin<", re.MULTILINE)


def firmware_pins(source: str) -> dict[str, int]:
    """BCM number of every net the firmware declares."""
    fields = [(match["net"], int(match["gpio"])) for match in _FIELD.finditer(source)]
    if len(fields) != len(_DECLARATION.findall(source)):
        raise ValueError("a firmware pin does not name its net")
    pins = dict(fields)
    if len(pins) != len(fields):
        raise ValueError("a net is declared twice")
    return pins


def expected_pins() -> dict[str, int]:
    """BCM number of every net in the shared contract."""
    return {signal.value: gpio for signal, gpio in HOST_GPIO.items()}


_EXAMPLE = """
pub struct LedPins {
    /// Net `LED_DATA`.
    pub data: Pin<20, Output>,
    /// Net `LED_EN`. Active high; the board pulls it down, so the LEDs have no
    /// power until firmware asks for it.
    pub enable: Pin<26, Output>,
}
"""


class FirmwarePinsTest(unittest.TestCase):
    def test_firmware_uses_the_shared_gpio_for_every_net(self) -> None:
        self.assertEqual(firmware_pins(SOURCE.read_text()), expected_pins())

    def test_parser_reads_nets_past_longer_comments(self) -> None:
        self.assertEqual(firmware_pins(_EXAMPLE), {"LED_DATA": 20, "LED_EN": 26})

    def test_a_pin_moved_on_one_side_alone_is_noticed(self) -> None:
        moved = firmware_pins(_EXAMPLE.replace("Pin<26,", "Pin<27,"))
        self.assertNotEqual(moved["LED_EN"], expected_pins()["LED_EN"])

    def test_two_swapped_pins_are_noticed(self) -> None:
        swapped = _EXAMPLE.replace("Pin<26,", "Pin<X,").replace("Pin<20,", "Pin<26,")
        self.assertEqual(
            firmware_pins(swapped.replace("Pin<X,", "Pin<20,")),
            {"LED_DATA": 26, "LED_EN": 20},
        )

    def test_a_pin_without_a_net_name_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "does not name its net"):
            firmware_pins(_EXAMPLE.replace("/// Net `LED_DATA`.", "/// Data."))

    def test_a_net_declared_twice_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "declared twice"):
            firmware_pins(_EXAMPLE.replace("`LED_DATA`", "`LED_EN`"))


if __name__ == "__main__":
    unittest.main()
