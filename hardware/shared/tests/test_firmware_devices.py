"""The firmware opens each line and bus of the Pi as the board needs it.

Read from its source text: these few calls run only on a real Pi. What the firmware asks of
the kernel for a line is tested in `linux_gpio.rs` itself.
"""

import re
import unittest
from pathlib import Path

FIRMWARE = Path(__file__).resolve().parents[3] / "apps/firmware/src"
GPIO = (FIRMWARE / "hardware/linux_gpio.rs").read_text()
I2C_PLAN = (FIRMWARE / "hardware/linux_i2c/plan.rs").read_text()
DEVICES = (FIRMWARE / "devices.rs").read_text()
MAIN = (FIRMWARE / "main.rs").read_text()

LEVELS = {
    "is_high": "Ok(self.0.lone_value().map_err(LinuxGpioError)? == Value::Active)",
    "is_low": "self.is_high().map(|high| !high)",
    "set_low": "self.drive(PinState::Low)",
    "set_high": "self.drive(PinState::High)",
}


def levels(source: str) -> dict[str, str]:
    """The one line in each function that reads or drives a level."""
    found = re.finditer(r"fn (\w+)\(&mut self\)[^{]*\{\n\s*(.*)\n\s*\}", source)
    return {function[1]: function[2] for function in found}


class FirmwareDevicesTest(unittest.TestCase):
    def test_a_line_is_read_and_driven_at_its_electrical_level(self) -> None:
        self.assertEqual(levels(GPIO), LEVELS)
        self.assertIn(".set_lone_value(value(state))", GPIO)

    def test_nothing_is_added_to_a_request_that_the_rust_test_reads(self) -> None:
        # One for the inputs and one for the outputs.
        sent = re.findall(r"Self::builder\(chip.*\)\s+\.request\(\)", GPIO)
        self.assertEqual(len(sent), 2)

    def test_each_driver_opens_its_own_bus(self) -> None:
        opened = re.findall(r"(LinuxI2c|HallSensors)::open\((\w+)", DEVICES + MAIN)
        self.assertEqual(
            set(opened), {("LinuxI2c", "TOUCH_BUS"), ("HallSensors", "SENSOR_BUS")}
        )

    def test_an_i2c_address_goes_out_as_it_is(self) -> None:
        self.assertIn(".with_address(u16::from(address)))", I2C_PLAN)


if __name__ == "__main__":
    unittest.main()
