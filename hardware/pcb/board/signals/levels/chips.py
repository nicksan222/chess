"""The signal pins of every chip on the board, by product and pin number.

Each value comes from the data sheet named above its table, at the worst end over
temperature. The LED is the exception: its sheet gives no output strength and no leakage.
The values with a public name also serve `noise_limits` and `bus_edges`.
"""

from collections.abc import Mapping

from .pins import Chip, Drive, Level, LevelShifter, Pin, Reads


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

# Opsco SK9822-001 B/1: pins page 4, input levels page 6, the strictest of all LEDs of this
# kind. Only at the lowest supply, 4.5 V, does the SK9822-A ask for 25 mV more: a fixed 3.4 V
# (SK9822-A-000 B/0, page 6), where the buffer still gives 3.8 V. Inputs survive 0.3 V beyond
# the supply: SPC/SK9822 Rev 01, page 4, an older sheet of the same LED. Assumed, because both
# are silent: outputs lose 0.5 V at 1 mA and survive as much as the inputs, and inputs leak
# 10 uA. These outputs are far weaker than those that `led_links` assumes, because a weak
# output is the hard case for a steady level.
_LED_SURVIVES = Level(0.3, of_supply=1)
_LED = Chip(
    "4",
    {
        **_same(
            "1 2",
            Pin(
                reads=Reads(Level(of_supply=0.3), Level(of_supply=0.75)),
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

# ProTek 05150.R16, page 2: 5 uA at 5 V, and the diode in its middle breaks down at 6 V. Its
# supply pin is open, so nothing else holds the lines.
_TOUCH_CLAMP = Chip(
    "5", _same("1 3 4 6", Pin(leakage_amps=5e-6, survives_volts=Level(6.0)))
)

# onsemi BSS138LT1/D Rev. 8, page 2: 10 ohm at 2.75 V between gate and source. On this board
# 2.6 V are certain, and twice the resistance is assumed for them.
TOUCH_SHIFTER = LevelShifter(
    gate="1", source="2", drain="3", threshold_volts=0.5, ohms=(1.0, 20.0)
)
# The same page: the most that its gate and its drain add to a line. The screen module has three
# of the same MOSFET.
BSS138_GATE_PF, BSS138_DRAIN_PF = 50.0, 25.0
LEVEL_SHIFTERS: Mapping[str, LevelShifter] = {"TOUCH_BUS_MOSFET": TOUCH_SHIFTER}

CHIPS: Mapping[str, Chip] = {
    "HALL_SENSOR": _HALL_SENSOR,
    "TCA9554": _EXPANDER,
    "AHCT125": _LED_BUFFER,
    "SK9822": _LED,
    "LED_CURRENT_SWITCH": _LED_SWITCH,
    "TOUCH_ESD_ARRAY": _TOUCH_CLAMP,
}
