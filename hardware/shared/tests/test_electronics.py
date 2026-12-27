"""Tests for shared electronic pin models, references and connection values."""

import json
import unittest
from typing import cast

from shared.components import BOARD_COMPONENTS, LED_CURRENT_SWITCH, RES_1K
from shared.electronics import (
    RETIRED_REFERENCES,
    Ahct125Component,
    Ahct125Pin,
    CapacitorComponent,
    ComponentReference,
    DisplayConnectorComponent,
    DisplayConnectorPin,
    EfuseComponent,
    EfusePin,
    ElectronicComponent,
    Endpoint,
    HallSensorComponent,
    HallSensorPin,
    LedCurrentSwitchComponent,
    LedCurrentSwitchPin,
    RaspberryPiHeaderComponent,
    RaspberryPiHeaderPin,
    ResistorComponent,
    ResistorPin,
    RockerHeaderComponent,
    Sk9822Component,
    Sk9822Pin,
    Tca9554Component,
    Tca9554Pin,
    TouchEsdArrayComponent,
    TouchEsdArrayPin,
    TvsDiodeComponent,
    TvsDiodePin,
    UsbCReceptacleComponent,
    UsbCReceptaclePin,
    sk9822,
)

_MODEL_CLAIMS = (
    Ahct125Component.supports_part_key,
    CapacitorComponent.supports_part_key,
    DisplayConnectorComponent.supports_part_key,
    EfuseComponent.supports_part_key,
    HallSensorComponent.supports_part_key,
    LedCurrentSwitchComponent.supports_part_key,
    RaspberryPiHeaderComponent.supports_part_key,
    ResistorComponent.supports_part_key,
    RockerHeaderComponent.supports_part_key,
    Sk9822Component.supports_part_key,
    Tca9554Component.supports_part_key,
    TouchEsdArrayComponent.supports_part_key,
    TvsDiodeComponent.supports_part_key,
    UsbCReceptacleComponent.supports_part_key,
)


class EndpointTest(unittest.TestCase):
    def test_endpoint_preserves_sorted_serialized_connection_shape(self) -> None:
        endpoints = [Endpoint("U2", "1"), Endpoint("U1", "2")]

        self.assertEqual(
            [endpoint.reference for endpoint in sorted(endpoints)], ["U1", "U2"]
        )
        self.assertEqual(json.loads(json.dumps(endpoints)), [["U2", "1"], ["U1", "2"]])

    def test_enum_pin_finds_the_serialized_string_endpoint(self) -> None:
        serialized = Endpoint("U1", "1")
        typed = Endpoint("U1", Sk9822Pin.DATA_IN)

        self.assertEqual(typed, serialized)
        self.assertEqual(hash(typed), hash(serialized))
        self.assertEqual({serialized: "data in"}[typed], "data in")


class ComponentReferenceTest(unittest.TestCase):
    def test_every_role_has_a_reference_of_its_own(self) -> None:
        # Two roles with one reference would silently become aliases of one enum member.
        self.assertEqual(len(ComponentReference.__members__), len(ComponentReference))

    def test_no_role_uses_a_retired_reference(self) -> None:
        self.assertFalse(RETIRED_REFERENCES & set(ComponentReference))

    def test_a_retired_reference_is_recognised(self) -> None:
        for reference in ("J2", "SW1", "SW13", "TP7", "F1"):
            with self.subTest(reference=reference):
                self.assertIn(reference, RETIRED_REFERENCES)


class ComponentModelTest(unittest.TestCase):
    def test_every_board_part_has_one_pin_model(self) -> None:
        for part in BOARD_COMPONENTS:
            with self.subTest(part=part.key):
                self.assertEqual(sum(claims(part.key) for claims in _MODEL_CLAIMS), 1)

    def test_a_component_needs_a_reference_and_an_approved_part(self) -> None:
        with self.assertRaisesRegex(ValueError, "reference must not be empty"):
            ResistorComponent("")

        class NoPart(ElectronicComponent[ResistorPin]):
            pin_type = ResistorPin
            specs = ()

        with self.assertRaisesRegex(TypeError, "must own an approved component"):
            NoPart("R1")

    def test_a_model_refuses_parts_pins_and_names_it_does_not_own(self) -> None:
        self.assertFalse(ResistorComponent.supports_part_key(LED_CURRENT_SWITCH.key))
        self.assertTrue(ResistorComponent.supports_part_key(RES_1K.key))
        switch = LedCurrentSwitchComponent(ComponentReference.LED_SWITCH)
        with self.assertRaisesRegex(TypeError, "expects LedCurrentSwitchPin"):
            # The type checker refuses this too; netlists arrive as plain strings.
            switch.get_pin(
                cast(LedCurrentSwitchPin, cast(object, ResistorPin.TERMINAL_A))
            )
        with self.assertRaisesRegex(KeyError, "no logical pin"):
            switch.get_pin_by_number("7")


class LedChainTest(unittest.TestCase):
    """The figures of the SK9822 that the firmware and the current budget rely on."""

    def test_frames_match_the_datasheet(self) -> None:
        self.assertEqual(sk9822.FRAME_COLOUR_ORDER, ("green", "red", "blue"))
        self.assertEqual(sk9822.START_FRAME_BITS, 32)
        self.assertEqual(sk9822.BRIGHTNESS_LEVELS, 32)
        self.assertEqual(sk9822.BLANK_LED_FRAME, b"\xe0\x00\x00\x00")
        self.assertEqual(sk9822.CLOCK_HZ_MAX, 10_000_000)

    def test_the_end_frame_clocks_the_last_led(self) -> None:
        for leds, bits in ((1, 32), (64, 32), (65, 33), (144, 72)):
            with self.subTest(leds=leds):
                self.assertEqual(sk9822.end_frame_bits(leds), bits)

    def test_supply_limits_match_the_datasheet(self) -> None:
        self.assertEqual(
            (
                sk9822.SUPPLY_MIN_VOLTS,
                sk9822.SUPPLY_RECOMMENDED_MAX_VOLTS,
                sk9822.SUPPLY_ABSOLUTE_MAX_VOLTS,
            ),
            (4.5, 5.3, 5.5),
        )

    def test_the_brightest_frame_stays_below_the_switch_limit(self) -> None:
        """Data sheet section 3: 64 LEDs, all white at 3/31 brightness."""
        white = 3 * sk9822.CHANNEL_AMPS_MAX
        frame = 64 * (white * 3 / (sk9822.BRIGHTNESS_LEVELS - 1) + sk9822.STATIC_AMPS)
        self.assertAlmostEqual(sk9822.LED_FRAME_AMPS_MAX, frame, places=3)
        self.assertLess(sk9822.LED_FRAME_AMPS_MAX, 0.547)

    def test_the_switch_has_time_to_charge_the_led_capacitor(self) -> None:
        self.assertEqual(sk9822.LED_ENABLE_BLANKING_S, 0.010)
        self.assertEqual(sk9822.LED_FAULT_MASK_S, 0.020)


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

    def test_efuse_pins_match_the_tps259470_table(self) -> None:
        self.assertEqual(
            {pin.name: pin.value for pin in EfusePin},
            {
                "ENABLE_UVLO": "1",
                "OVERVOLTAGE_LOCKOUT": "2",
                "AUXILIARY_OFF": "3",
                "FAULT_N": "4",
                "INPUT": "5",
                "OUTPUT": "6",
                "SLEW_RATE": "7",
                "GROUND": "8",
                "CURRENT_LIMIT": "9",
                "OVERCURRENT_TIMER": "10",
            },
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
        self.assertEqual(
            [pin.value for pin in Tca9554Component.input_pins()],
            ["4", "5", "6", "7", "9", "10", "11", "12"],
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
        self.assertEqual(
            {pin.value for pin in Sk9822Component.input_pins()}, {"1", "2"}
        )
        self.assertEqual(
            {pin.value for pin in Sk9822Component.output_pins()}, {"5", "6"}
        )

    def test_small_parts_match_their_datasheets(self) -> None:
        self.assertEqual(
            {pin.name: pin.value for pin in HallSensorPin},
            {"SUPPLY": "1", "ACTIVE_LOW_OUTPUT": "2", "GROUND": "3"},
        )
        # The four lines of the touch protection are equal; the two supply pins are not.
        self.assertEqual(
            (TouchEsdArrayPin.GROUND.value, TouchEsdArrayPin.SUPPLY.value), ("2", "5")
        )
        self.assertEqual(
            (TvsDiodePin.CATHODE.value, TvsDiodePin.ANODE.value), ("1", "2")
        )

    def test_screen_cable_follows_the_module_from_its_vcc_end(self) -> None:
        self.assertEqual(
            [pin.name for pin in DisplayConnectorPin],
            [
                "THREE_VOLTS_THREE",
                "BACKLIGHT",
                "GROUND",
                "CLOCK",
                "DATA_TO_DISPLAY",
                "DATA_FROM_DISPLAY",
                "DATA_OR_COMMAND",
                "DISPLAY_RESET_N",
                "DISPLAY_SELECT_N",
                "CARD_SELECT_N",
                "UNUSED_11",
                "TOUCH_RESET_N",
                "TOUCH_CLOCK",
                "TOUCH_DATA",
                "TOUCH_INTERRUPT_N",
                "UNUSED_16",
                "UNUSED_17",
                "UNUSED_18",
            ],
        )
        self.assertEqual(
            [pin.value for pin in DisplayConnectorComponent("J5").get_pins()],
            [str(number) for number in range(1, 19)],
        )

    def test_usb_socket_groups_supply_and_ground_contacts(self) -> None:
        self.assertEqual(
            {pin.value for pin in UsbCReceptacleComponent.supply_pins()},
            {"A4", "A9", "B4", "B9"},
        )
        self.assertEqual(
            {pin.value for pin in UsbCReceptacleComponent.ground_pins()},
            {"A1", "A12", "B1", "B12", "SH"},
        )
        self.assertEqual(
            (UsbCReceptaclePin.CC1.value, UsbCReceptaclePin.CC2.value), ("A5", "B5")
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
