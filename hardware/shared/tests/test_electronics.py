"""Tests for shared electronic pin models, references and connection values."""

import json
import unittest
from typing import cast

from shared.components import BOARD_COMPONENTS, LED_CURRENT_SWITCH, RES_1K
from shared.electronics import (
    RETIRED_REFERENCES,
    Ahct125Component,
    CapacitorComponent,
    ComponentReference,
    DisplayConnectorComponent,
    DisplayConnectorPin,
    EfuseComponent,
    EfusePin,
    Endpoint,
    HallSensorComponent,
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
    TouchEsdArrayComponent,
    TvsDiodeComponent,
    UsbCReceptacleComponent,
    UsbCReceptaclePin,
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
