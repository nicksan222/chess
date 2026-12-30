"""References of the parts that the board addresses one by one, and the retired ones."""

from enum import StrEnum


class ComponentReference(StrEnum):
    """Semantic identities for individually addressed board components."""

    # Connectors
    HOST_GPIO_HEADER = "J1"
    DISPLAY_CONNECTOR = "J5"
    POWER_INPUT = "J6"
    ROCKER_HEADER = "J7"
    UART_PADS = "J8"
    # USB-C input
    INPUT_TVS = "D1"
    INPUT_CAPACITOR = "C141"
    INPUT_DAMPING = "R33"
    CC1_PULL_DOWN = "R20"
    CC2_PULL_DOWN = "R21"
    # Input switch: the transistor, what turns it on and off, and the chips that decide
    INPUT_SWITCH = "Q3"
    GATE_CLAMP = "Q4"
    CLAMP_RELEASE = "R42"
    GATE_PULL_DOWN = "R45"
    RAMP_SERIES = "R46"
    RAMP_CAPACITOR = "C162"
    GATE_HOLD = "C165"
    INPUT_COMPARATOR = "U80"
    INPUT_REFERENCE = "U81"
    REFERENCE_FEED = "R43"
    COMPARATOR_FEED = "R47"
    COMPARATOR_DIODE = "D2"
    COMPARATOR_SUPPLY = "C160"
    # It opens for a supply that is too high
    OVERVOLTAGE_TOP = "R4"
    OVERVOLTAGE_BOTTOM = "R5"
    OVERVOLTAGE_FILTER = "C144"
    OVERVOLTAGE_DRIVE = "R40"
    OVERVOLTAGE_WAIT_DIODE = "D3"
    # It opens for one that is too low, for a short, and for an open rocker
    LOW_SUPPLY_TOP = "R6"
    LOW_SUPPLY_BOTTOM = "R7"
    LOW_SUPPLY_FILTER = "C154"
    LOW_SUPPLY_OUTPUT_SHARE = "R48"
    LOW_SUPPLY_HOLD = "C163"
    # It waits before it closes
    WAIT_CAPACITOR = "C161"
    WAIT_DISCHARGE = "R44"
    WAIT_DRIVE = "R41"
    # +5V
    FIVE_VOLT_CERAMIC_1 = "C2"
    FIVE_VOLT_CERAMIC_2 = "C147"
    FIVE_VOLT_CERAMIC_3 = "C148"
    FIVE_VOLT_BULK = "C1"
    # Power rocker
    ROCKER_SERIES = "R19"
    ROCKER_LOAD = "R8"
    ROCKER_FILTER = "C164"
    # LED supply switch
    LED_SWITCH = "U76"
    LED_SWITCH_INPUT = "C149"
    LED_SWITCH_OUTPUT = "C150"
    LED_SWITCH_LIMIT = "R22"
    LED_ENABLE_SERIES = "R13"
    LED_ENABLE_PULL_DOWN = "R14"
    LED_FAULT_PULL_UP = "R23"
    LED_BULK = "C140"
    # LED data and clock
    LED_LEVEL_SHIFTER = "U5"
    LED_LEVEL_SHIFTER_BYPASS = "C7"
    LED_DATA_HOST_SERIES = "R29"
    LED_CLOCK_HOST_SERIES = "R28"
    LED_DATA_BUFFER_SERIES = "R38"
    LED_CLOCK_BUFFER_SERIES = "R37"
    LED_DATA_PULL_DOWN = "R17"
    LED_CLOCK_PULL_DOWN = "R18"
    LED_DATA_TERMINATION = "R9"
    LED_CLOCK_TERMINATION = "R25"
    # Screen and touch
    DISPLAY_CLOCK_SERIES = "R26"
    DISPLAY_DATA_SERIES = "R27"
    DISPLAY_CLOCK_CABLE_SERIES = "R35"
    DISPLAY_DATA_CABLE_SERIES = "R36"
    DISPLAY_ANSWER_SERIES = "R62"
    DISPLAY_SELECT_SERIES = "R64"
    DISPLAY_COMMAND_SERIES = "R65"
    DISPLAY_RESET_SERIES = "R66"
    DISPLAY_RESET_PULL_UP = "R60"
    DISPLAY_FUSE = "F1"
    DISPLAY_SUPPLY = "C151"
    DISPLAY_BYPASS = "C152"
    BACKLIGHT_SERIES = "R68"
    BACKLIGHT_FILTER = "C170"
    BACKLIGHT_PULL_DOWN = "R30"
    TOUCH_SDA_PULL_UP = "R31"
    TOUCH_SCL_PULL_UP = "R32"
    TOUCH_SDA_SERIES = "R70"
    TOUCH_SCL_SERIES = "R69"
    TOUCH_SDA_SHIFTER = "Q10"
    TOUCH_SCL_SHIFTER = "Q11"
    TOUCH_RESET_SERIES = "R67"
    TOUCH_RESET_PULL_UP = "R61"
    TOUCH_INTERRUPT_SERIES = "R63"
    TOUCH_ESD = "U77"
    # Serial console
    CONSOLE_RECEIVE_SERIES = "R34"


# References that no part may use, so an old drawing or repair note never points at a
# different part. F1 is in use again, because no board with the old F1 was ever built.
RETIRED_REFERENCES = frozenset(
    {
        *("J2", "J3", "J4", "Q1", "Q2", "U74", "U75"),
        *("R1", "R2", "R3", "R15", "R16", "R24"),
        *("C142", "C143", "C145", "C146", "C153"),
        *(f"SW{number}" for number in range(1, 14)),
        *(f"TP{number}" for number in range(1, 8)),
    }
)
