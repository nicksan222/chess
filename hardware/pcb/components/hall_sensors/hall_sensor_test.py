"""The square sensor: its land, its pins and an output that drives both ways."""

import unittest

from pcb.components.fan_out import fan_out
from pcb.components.hall_sensors.hall_sensor import HALL_SENSOR_DEFINITION, HallSensor
from pcb.components.native_part import NativePad, native_pads, reference_obstacles
from pcb.components.resistors.resistor_10_kilohm import Resistor10Kilohm
from pcb.harness import BoardOutline, Circuit, Net, PadShape, PinRole, Placement
from shared.electronics.hall_sensor import HallSensorPin

SUPPLY_V = 3.3


class Nets(Net):
    SUPPLY = "3V3"
    GROUND = "GND"
    SENSE = "SENSE"


def board() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(30, 30))
    place_sensor(circuit)
    return circuit


def place_sensor(circuit: Circuit[Nets]) -> HallSensor:
    return circuit.place(
        HallSensor,
        reference="HS64",
        placement=Placement(0, 0),
        purpose="component contract check",
        supply=Nets.SUPPLY,
        active_low_output=Nets.SENSE,
        ground=Nets.GROUND,
    )


class HallSensorTest(unittest.TestCase):
    def test_the_native_land_is_the_drawn_one(self) -> None:
        """TI SLVSDC7H p31, DBZ0003A land pattern example, 4214838/F.

        Three pads of 1.30 x 0.60: two 1.90 apart, the third 2.10 beside their middle.
        """

        def drawn(x_mm: float, y_mm: float, net: str) -> NativePad:
            return NativePad(x_mm, y_mm, 1.3, 0.6, PadShape.RECTANGLE, net)

        self.assertEqual(
            native_pads(board()),
            {
                "1": drawn(-1.05, 0.95, "3V3"),
                "2": drawn(-1.05, -0.95, "SENSE"),
                "3": drawn(1.05, 0, "GND"),
            },
        )

    def test_the_pin_roles_are_those_of_the_datasheet(self) -> None:
        """TI SLVSDC7H, Table 5-1; version FA has the push-pull output."""
        definition = HALL_SENSOR_DEFINITION
        self.assertEqual(definition.product.part_number, "DRV5032FADBZR")
        self.assertEqual(
            definition.pin_roles,
            {
                HallSensorPin.SUPPLY: PinRole.POWER_INPUT,
                HallSensorPin.ACTIVE_LOW_OUTPUT: PinRole.OUTPUT,
                HallSensorPin.GROUND: PinRole.POWER_INPUT,
            },
        )

    def test_the_marks_show_pin_one_and_the_name(self) -> None:
        marks = HALL_SENSOR_DEFINITION.markings
        assert marks.pin_one is not None
        # Beyond the body, which reaches 1.52 up.
        self.assertGreater(marks.pin_one.y_mm - 0.25, 1.52)
        self.assertLess(marks.pin_one.x_mm, 0)
        self.assertEqual(reference_obstacles(board()), [])

    def test_every_pin_can_leave_the_package(self) -> None:
        circuit = board()
        self.assertEqual(fan_out(circuit, power=(Nets.SUPPLY, Nets.GROUND)), {})
        self.assertEqual({via.net for via in circuit.vias()}, set(Nets))

    def output_volts(self, *, magnet: bool, load_to: Nets, load_from: Nets) -> float:
        """The simulated output with 10 kohm from it to one of the rails."""
        circuit = Circuit(Nets, outline=BoardOutline(30, 30))
        sensor = place_sensor(circuit)
        circuit.place(
            Resistor10Kilohm,
            reference="R1",
            placement=Placement(8, 0),
            purpose="load",
            terminal_a=load_from,
            terminal_b=load_to,
        )
        with circuit.check(
            "output", ground=Nets.GROUND, purpose="the output drives a load"
        ) as check:
            check.dc_supply("V1", Nets.SUPPLY, Nets.GROUND, volts=SUPPLY_V)
            check.drive_state(sensor, initial=magnet)
            check.voltage_at(
                sensor,
                HallSensorPin.ACTIVE_LOW_OUTPUT,
                between=(0, SUPPLY_V),
                because="the output stays between its rails",
            )
        (volts,) = circuit.run("output").values()
        return volts

    def test_a_magnet_pulls_the_output_low(self) -> None:
        volts = self.output_volts(
            magnet=True, load_from=Nets.SUPPLY, load_to=Nets.SENSE
        )
        # At most 0.3 V at 1 mA (SLVSDC7H 6.5); 0.32 mA through 10 kohm give a third.
        self.assertAlmostEqual(volts, SUPPLY_V * 300 / 10_300, places=3)

    def test_without_a_magnet_the_output_drives_high(self) -> None:
        """An open-drain sensor could not lift a load to ground."""
        volts = self.output_volts(
            magnet=False, load_from=Nets.SENSE, load_to=Nets.GROUND
        )
        # At least the supply less 0.35 V at 1 mA.
        self.assertAlmostEqual(volts, SUPPLY_V * 10_000 / 10_350, places=3)
