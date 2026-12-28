"""The signal pins of every chip on the board, by product and pin number.

Each value comes from the data sheet named above its table, at the worst end over
temperature. The LED is the exception: its sheet gives no output strength and no leakage.
The values with a public name also serve `noise_limits` and `bus_edges`.
"""

from collections.abc import Mapping

from .pins import Chip, Drive, Level, Pin, Reads


def _same(numbers: str, pin: Pin) -> dict[str, Pin]:
    return dict.fromkeys(numbers.split(), pin)


# TI SLVSDC7H: pins table 5-1, ratings 6.1, output 6.5. The FA version is push-pull.
HALL_SENSOR_HIGH = Drive(0.35, 1e-3)
_HALL_SENSOR = Chip(
    "1",
    {
        "2": Pin(
            drives_low=Drive(0.3, 1e-3),
            drives_high=HALL_SENSOR_HIGH,
            survives_volts=Level(0.3, of_supply=1),
        )
    },
)

# TI SCPS233E: pins page 4, ratings 6.1, levels 6.3, currents 6.5. With a supply above 3 V
# the sensor inputs need more than the usual 0.7 of it. Their 100 kohm pull-ups are counted
# as leakage.
_SURVIVES_6_VOLTS = Level(6.0)
EXPANDER_INPUT_LEVELS = Reads(Level(of_supply=0.2), Level(of_supply=0.8))
BUS_LEVELS = Reads(Level(of_supply=0.3), Level(of_supply=0.7))
EXPANDER_SINK = Drive(0.4, 3e-3)
_EXPANDER = Chip(
    "16",
    {
        **_same(
            "4 5 6 7 9 10 11 12",
            Pin(
                reads=EXPANDER_INPUT_LEVELS,
                leakage_amps=100e-6,
                survives_volts=_SURVIVES_6_VOLTS,
            ),
        ),
        "14": Pin(
            reads=BUS_LEVELS, leakage_amps=1e-6, survives_volts=_SURVIVES_6_VOLTS
        ),
        "15": Pin(
            reads=BUS_LEVELS,
            drives_low=EXPANDER_SINK,
            leakage_amps=1e-6,
            survives_volts=_SURVIVES_6_VOLTS,
        ),
    },
)

# TI SCLS264R: pins table 4-1, ratings 5.1, levels 5.2 and 5.4 at a supply of 4.5 V. The
# inputs take 5 V and more even while the chip has no supply.
_LED_BUFFER = Chip(
    "14",
    {
        **_same(
            "2 5",
            Pin(
                reads=Reads(Level(0.8), Level(2.0)),
                leakage_amps=1e-6,
                survives_volts=Level(7.0),
            ),
        ),
        **_same(
            "3 6",
            Pin(
                drives_low=Drive(0.44, 8e-3),
                drives_high=Drive(4.5 - 3.8, 8e-3),
                survives_volts=Level(0.5, of_supply=1),
            ),
        ),
    },
)

# Opsco SK9822-A-000 B/0: pins page 4, supply page 5, input levels page 6. Assumed, because
# the sheet is silent: outputs lose 0.5 V at 1 mA, inputs leak 10 uA, and a pin survives
# 0.3 V beyond the supply, as usual for CMOS. These outputs are far weaker than those that
# `led_links` assumes, because a weak output is the hard case for a steady level.
_LED_SURVIVES = Level(0.3, of_supply=1)
_LED = Chip(
    "4",
    {
        **_same(
            "1 2",
            Pin(
                reads=Reads(Level(1.6), Level(3.4)),
                leakage_amps=10e-6,
                survives_volts=_LED_SURVIVES,
            ),
        ),
        **_same(
            "5 6",
            Pin(
                drives_low=Drive(0.5, 1e-3),
                drives_high=Drive(0.5, 1e-3),
                survives_volts=_LED_SURVIVES,
            ),
        ),
    },
)

# TI SLVS841G: pins page 4, ratings 6.1, levels 6.3, fault output and leakage 6.5.
_SURVIVES_7_VOLTS = Level(7.0)
LED_SWITCH_LEVELS = Reads(Level(0.66), Level(1.1))
LED_FAULT_SINK = Drive(0.18, 1e-3)
_LED_SWITCH = Chip(
    "1",
    {
        "3": Pin(
            reads=LED_SWITCH_LEVELS,
            leakage_amps=0.5e-6,
            survives_volts=_SURVIVES_7_VOLTS,
        ),
        "4": Pin(
            drives_low=LED_FAULT_SINK,
            leakage_amps=1e-6,
            survives_volts=_SURVIVES_7_VOLTS,
        ),
    },
)

# TI SLVSFC9C: pins table 5-1, ratings 6.1, leakage 6.5. The fault output has only a typical
# resistance, 12.3 ohm, so it is not described as a driver. Nothing on the board reads it.
_EFUSE = Chip("5", {"4": Pin(leakage_amps=1e-6, survives_volts=Level(6.5))})

# ProTek 05150.R16, page 2: 5 uA at 5 V. The diodes to the supply start to conduct at 0.5 V.
_TOUCH_CLAMP = Chip(
    "5",
    _same(
        "1 3 4 6",
        Pin(leakage_amps=5e-6, survives_volts=Level(0.5, of_supply=1)),
    ),
)

CHIPS: Mapping[str, Chip] = {
    "HALL_SENSOR": _HALL_SENSOR,
    "TCA9554": _EXPANDER,
    "AHCT125": _LED_BUFFER,
    "SK9822": _LED,
    "LED_CURRENT_SWITCH": _LED_SWITCH,
    "EFUSE": _EFUSE,
    "TOUCH_ESD_ARRAY": _TOUCH_CLAMP,
}
