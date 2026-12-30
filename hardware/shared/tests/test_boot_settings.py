"""Every supported Pi must read the boot settings meant for it, its processor limit included.

How much current a Pi draws at its limit is not shown here: that is measured on the board.
"""

import unittest

from shared.dimensions.raspberry_pi import PI_MODELS
from shared.tests.boot_settings import IMAGE, SECTIONS, boot_lines, lines_read_by

# In megahertz. The Zero 2 W has the processor of the 3 Model B in another package
# (Raspberry Pi documentation, "RP3A0"), so it gets the same limit.
PROCESSOR_LIMITS = {
    "Raspberry Pi 3 Model B": "arm_freq=800",
    "Raspberry Pi 3 Model B+": "arm_freq=800",
    "Raspberry Pi 3 Model A+": "arm_freq=800",
    "Raspberry Pi 4 Model B": "arm_freq=1000",
    "Raspberry Pi Zero 2 W": "arm_freq=800",
    # The lowest that the maker supports: documentation, "Overclocking options",
    # `arm_freq_min`.
    "Raspberry Pi 5": "arm_freq=1500",
}


def processor_limits(image: str) -> dict[str, str]:
    """The last limit that each Pi reads, or nothing if it runs at full speed."""
    limits: dict[str, str] = {}
    for model in SECTIONS:
        for line in lines_read_by(model, boot_lines(image)):
            if line.startswith("arm_freq="):
                limits[model] = line
    return limits


class BootSettingsTest(unittest.TestCase):
    def test_every_supported_pi_is_listed(self) -> None:
        models = {model.name for model in PI_MODELS}
        self.assertEqual(set(SECTIONS), models)
        self.assertEqual(set(PROCESSOR_LIMITS), models)

    def test_every_pi_reads_its_processor_limit(self) -> None:
        self.assertEqual(processor_limits(IMAGE.read_text()), PROCESSOR_LIMITS)

    def test_a_pi_without_a_section_is_noticed(self) -> None:
        for section, unlimited in (
            ("[pi02]", {"Raspberry Pi Zero 2 W"}),
            ("[pi4]", {"Raspberry Pi 4 Model B"}),
            ("[pi5]", {"Raspberry Pi 5"}),
        ):
            image = IMAGE.read_text().replace(section, "[pi3+]")
            missing = set(PROCESSOR_LIMITS) - set(processor_limits(image))
            self.assertEqual(missing, unlimited)

    def test_lines_come_from_the_layer_and_from_the_image(self) -> None:
        image = (
            "    # A comment.\n"
            '    ENABLE_UART = "1"\n'
            '    RPI_EXTRA_CONFIG = "arm_64bit=1\\n"\n'
            '    RPI_EXTRA_CONFIG .= "[pi4]\\narm_freq=1000\\n"\n'
            '    RPI_EXTRA_CONFIG .= "[all]\\ngpio=5=pu\\n"\n'
        )
        lines = boot_lines(image)
        everywhere = ("enable_uart=1", "arm_64bit=1", "gpio=5=pu")
        self.assertEqual(lines_read_by("Raspberry Pi 3 Model B", lines), everywhere)
        self.assertEqual(
            lines_read_by("Raspberry Pi 4 Model B", lines),
            ("enable_uart=1", "arm_64bit=1", "arm_freq=1000", "gpio=5=pu"),
        )

    def test_an_unknown_setting_or_section_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "what ENABLE_CAN = 1 does"):
            boot_lines('    ENABLE_CAN = "1"\n')
        for unread in (
            'RPI_EXTRA_CONFIG:append = "gpio=26=op,dh\\n"',
            'RPI_EXTRA_CONFIG += "gpio=26=op,dh\\n"',
            'CORE_FREQ = "500"',
        ):
            with (
                self.subTest(unread=unread),
                self.assertRaisesRegex(ValueError, "nobody wrote down"),
            ):
                boot_lines(f"    {unread}\n")
        with self.assertRaisesRegex(ValueError, r"which Pi reads \[cm5\]"):
            lines_read_by("Raspberry Pi 5", ("[cm5]", "arm_freq=1000"))


if __name__ == "__main__":
    unittest.main()
