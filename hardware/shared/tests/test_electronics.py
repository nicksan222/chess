"""Tests for the shared pin tables, references and LED figures."""

import unittest

from shared.electronics import (
    RETIRED_REFERENCES,
    Ahct125Pin,
    ComponentReference,
    DisplayConnectorPin,
    DualComparatorPin,
    HallSensorPin,
    InputTransistorPin,
    LedCurrentSwitchPin,
    PnpTransistorPin,
    RaspberryPiHeaderPin,
    ShuntReferencePin,
    SignalDiodePin,
    Sk9822Pin,
    Tca9554Pin,
    TouchBusMosfetPin,
    TouchEsdArrayPin,
    TvsDiodePin,
    UsbCReceptaclePin,
    sk9822,
)


class ComponentReferenceTest(unittest.TestCase):
    def test_every_role_has_a_reference_of_its_own(self) -> None:
        # Two roles with one reference would silently become aliases of one enum member.
        self.assertEqual(len(ComponentReference.__members__), len(ComponentReference))

    def test_no_role_uses_a_retired_reference(self) -> None:
        self.assertFalse(RETIRED_REFERENCES & set(ComponentReference))

    def test_a_retired_reference_is_recognised(self) -> None:
        for reference in ("J2", "SW1", "SW13", "TP7", "U74", "U75"):
            with self.subTest(reference=reference):
                self.assertIn(reference, RETIRED_REFERENCES)


class LedChainTest(unittest.TestCase):
    """The figures of the SK9822 that the firmware and the current budget rely on."""

    def test_frames_match_the_datasheet(self) -> None:
        self.assertEqual(sk9822.FRAME_COLOUR_ORDER, ("blue", "green", "red"))
        self.assertEqual(sk9822.START_FRAME_BITS, 32)
        self.assertEqual(sk9822.BRIGHTNESS_LEVELS, 32)
        self.assertEqual(sk9822.BLANK_LED_FRAME, b"\xe0\x00\x00\x00")
        self.assertEqual(sk9822.CLOCK_HZ_MAX, 8_000_000)

    def test_supply_limits_match_the_datasheet(self) -> None:
        self.assertEqual(
            (
                sk9822.SUPPLY_MIN_VOLTS,
                sk9822.SUPPLY_RECOMMENDED_MAX_VOLTS,
                sk9822.SUPPLY_ABSOLUTE_MAX_VOLTS,
            ),
            (4.5, 5.3, 5.5),
        )

    def test_each_led_is_counted_with_the_most_that_its_maker_allows(self) -> None:
        """Of all sheets of this maker, SK9822-A-000 Rev B/0, page 6, has the highest figure:
        16 to 21 mA per colour. The standing current is 1 mA, a typical value, in each."""
        self.assertEqual((sk9822.CHANNEL_AMPS_MAX, sk9822.STATIC_AMPS), (0.021, 0.001))

    def test_the_brightest_frame_stays_below_the_switch_limit(self) -> None:
        """A fifth below all white at 3/31 brightness."""
        white = 3 * sk9822.CHANNEL_AMPS_MAX
        colours = 64 * white * 3 / (sk9822.BRIGHTNESS_LEVELS - 1)
        left = sk9822.LED_FRAME_AMPS_MAX - 64 * sk9822.STATIC_AMPS
        self.assertAlmostEqual(left / colours, 0.784, places=3)
        self.assertLess(sk9822.LED_FRAME_AMPS_MAX, 0.547)

    def test_the_switch_has_time_to_charge_the_led_capacitor(self) -> None:
        self.assertEqual(sk9822.LED_ENABLE_BLANKING_S, 0.025)
        self.assertEqual(sk9822.LED_FAULT_MASK_S, 0.050)


class PinTableTest(unittest.TestCase):
    """Pin numbers written out from the datasheets, so a slip in a model is noticed."""

    def test_led_switch_pins_match_the_tps2553_table(self) -> None:
        self.assertEqual(
            {pin.name: pin.value for pin in LedCurrentSwitchPin},
            {
                "INPUT": "1",
                "GROUND": "2",
                "ENABLE": "3",
                "FAULT_N": "4",
                "CURRENT_LIMIT": "5",
                "OUTPUT": "6",
            },
        )

    def test_input_transistor_pins_match_the_drawing_of_diodes(self) -> None:
        self.assertEqual(
            {pin.name: pin.value for pin in InputTransistorPin},
            {
                "SOURCE_1": "1",
                "SOURCE_2": "2",
                "SOURCE_3": "3",
                "GATE": "4",
                "DRAIN_5": "5",
                "DRAIN_6": "6",
                "DRAIN_7": "7",
                "DRAIN_8": "8",
            },
        )

    def test_comparator_pins_match_the_lm393_table(self) -> None:
        self.assertEqual(
            {pin.name: pin.value for pin in DualComparatorPin},
            {
                "OUTPUT_1": "1",
                "MINUS_1": "2",
                "PLUS_1": "3",
                "GROUND": "4",
                "PLUS_2": "5",
                "MINUS_2": "6",
                "OUTPUT_2": "7",
                "SUPPLY": "8",
            },
        )

    def test_the_small_parts_of_the_input_switch_match_their_drawings(self) -> None:
        """MMBT3906LT1/D style 6, TLV431A/D page 1, and the marked end of a diode."""
        self.assertEqual(
            [(pin.name, pin.value) for pin in PnpTransistorPin],
            [("BASE", "1"), ("EMITTER", "2"), ("COLLECTOR", "3")],
        )
        self.assertEqual(
            [(pin.name, pin.value) for pin in ShuntReferencePin],
            [("REFERENCE", "1"), ("CATHODE", "2"), ("ANODE", "3")],
        )
        self.assertEqual(
            [(pin.name, pin.value) for pin in SignalDiodePin],
            [("CATHODE", "1"), ("ANODE", "2")],
        )

    def test_expander_pins_match_the_tca9554_table(self) -> None:
        self.assertEqual(
            {pin.name: pin.value for pin in Tca9554Pin},
            {
                "ADDRESS_0": "1",
                "ADDRESS_1": "2",
                "ADDRESS_2": "3",
                "P0": "4",
                "P1": "5",
                "P2": "6",
                "P3": "7",
                "GROUND": "8",
                "P4": "9",
                "P5": "10",
                "P6": "11",
                "P7": "12",
                "INTERRUPT": "13",
                "I2C_CLOCK": "14",
                "I2C_DATA": "15",
                "SUPPLY": "16",
            },
        )

    def test_buffer_pins_match_the_ahct125_table(self) -> None:
        self.assertEqual(
            {pin.name: pin.value for pin in Ahct125Pin},
            {
                "BUFFER_1_OUTPUT_ENABLE": "1",
                "BUFFER_1_INPUT": "2",
                "BUFFER_1_OUTPUT": "3",
                "BUFFER_2_OUTPUT_ENABLE": "4",
                "BUFFER_2_INPUT": "5",
                "BUFFER_2_OUTPUT": "6",
                "GROUND": "7",
                "BUFFER_3_OUTPUT": "8",
                "BUFFER_3_INPUT": "9",
                "BUFFER_3_OUTPUT_ENABLE": "10",
                "BUFFER_4_OUTPUT": "11",
                "BUFFER_4_INPUT": "12",
                "BUFFER_4_OUTPUT_ENABLE": "13",
                "SUPPLY": "14",
            },
        )

    def test_led_pins_match_the_sk9822_table(self) -> None:
        self.assertEqual(
            {pin.name: pin.value for pin in Sk9822Pin},
            {
                "DATA_IN": "1",
                "CLOCK_IN": "2",
                "GROUND": "3",
                "FIVE_VOLTS": "4",
                "CLOCK_OUT": "5",
                "DATA_OUT": "6",
            },
        )

    def test_small_parts_match_their_datasheets(self) -> None:
        self.assertEqual(
            {pin.name: pin.value for pin in HallSensorPin},
            {"SUPPLY": "1", "ACTIVE_LOW_OUTPUT": "2", "GROUND": "3"},
        )
        self.assertEqual(
            {pin.name: pin.value for pin in TouchBusMosfetPin},
            {"GATE": "1", "SOURCE": "2", "DRAIN": "3"},
        )
        # The four lines of the touch protection are equal; the two supply pins are not.
        self.assertEqual(
            (TouchEsdArrayPin.GROUND.value, TouchEsdArrayPin.SUPPLY.value), ("2", "5")
        )
        self.assertEqual(
            (TvsDiodePin.CATHODE.value, TvsDiodePin.ANODE.value), ("1", "2")
        )

    def test_the_header_of_the_ribbon_follows_the_print_on_the_module(self) -> None:
        """LCDWIKI MSP3526 schematic (2023-03-27), J2, and the print beside its pins:
        VCC, GND, LCD_CS, LCD_RST, LCD_RS, SDI, SCK, LED, SDO, CTP_SCL, CTP_RST, CTP_SDA,
        CTP_INT and SD_CS.
        """
        self.assertEqual(
            [pin.name for pin in DisplayConnectorPin],
            [
                "FIVE_VOLTS",
                "GROUND",
                "DISPLAY_SELECT_N",
                "DISPLAY_RESET_N",
                "DATA_OR_COMMAND",
                "DATA_TO_DISPLAY",
                "CLOCK",
                "BACKLIGHT",
                "DATA_FROM_DISPLAY",
                "TOUCH_CLOCK",
                "TOUCH_RESET_N",
                "TOUCH_DATA",
                "TOUCH_INTERRUPT_N",
                "CARD_SELECT_N",
            ],
        )
        self.assertEqual(
            [pin.value for pin in DisplayConnectorPin],
            [str(number) for number in range(1, 15)],
        )

    def test_usb_socket_names_supply_and_ground_contacts(self) -> None:
        contacts = {
            role: {pin.value for pin in UsbCReceptaclePin if pin.name.startswith(role)}
            for role in ("VBUS", "GROUND")
        }
        self.assertEqual(contacts["VBUS"], {"A4", "A9", "B4", "B9"})
        self.assertEqual(contacts["GROUND"], {"A1", "A12", "B1", "B12"})
        self.assertEqual(
            (
                UsbCReceptaclePin.CC1.value,
                UsbCReceptaclePin.CC2.value,
                UsbCReceptaclePin.SHELL.value,
            ),
            ("A5", "B5", "SH"),
        )

    def test_header_enum_has_forty_consecutive_pins_and_reads_their_gpio(self) -> None:
        self.assertEqual(
            [pin.value for pin in RaspberryPiHeaderPin],
            [str(number) for number in range(1, 41)],
        )
        self.assertEqual(RaspberryPiHeaderPin.LED_CLK_GPIO21.gpio, 21)
        self.assertIsNone(RaspberryPiHeaderPin.GROUND_6.gpio)
        self.assertIsNone(RaspberryPiHeaderPin.THREE_VOLTS_THREE.gpio)


if __name__ == "__main__":
    unittest.main()
