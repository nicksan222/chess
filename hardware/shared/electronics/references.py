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
    # USB-C input and eFuse
    INPUT_TVS = "D1"
    INPUT_EFUSE = "U74"
    INPUT_CAPACITOR = "C141"
    INPUT_BYPASS = "C153"
    INPUT_DAMPING = "R33"
    CC1_PULL_DOWN = "R20"
    CC2_PULL_DOWN = "R21"
    EFUSE_CURRENT_LIMIT = "R3"
    EFUSE_SLEW_RATE = "C142"
    EFUSE_OVERLOAD_TIMER = "C143"
    EFUSE_OVERVOLTAGE_FILTER = "C144"
    EFUSE_OVERVOLTAGE_TOP = "R4"
    EFUSE_OVERVOLTAGE_BOTTOM = "R5"
    EFUSE_ENABLE_TOP = "R6"
    EFUSE_ENABLE_BOTTOM = "R7"
    EFUSE_ENABLE_FILTER = "C154"
    EFUSE_FAULT_PULL_UP = "R24"
    EFUSE_OUTPUT_1 = "C2"
    EFUSE_OUTPUT_2 = "C147"
    EFUSE_OUTPUT_3 = "C148"
    FIVE_VOLT_BULK = "C1"
    # Power rocker
    ROCKER_SERIES = "R19"
    ROCKER_LOAD = "R8"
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
    DISPLAY_SUPPLY = "C151"
    DISPLAY_BYPASS = "C152"
    BACKLIGHT_PULL_DOWN = "R30"
    TOUCH_SDA_PULL_UP = "R31"
    TOUCH_SCL_PULL_UP = "R32"
    TOUCH_ESD = "U77"
    # Serial console
    CONSOLE_RECEIVE_SERIES = "R34"


# References that no part may use, so an old drawing or repair note never points at a
# different part.
RETIRED_REFERENCES = frozenset(
    {
        *("J2", "J3", "J4", "F1", "Q1", "Q2", "U75"),
        *("R1", "R2", "R15", "R16", "C145", "C146"),
        *(f"SW{number}" for number in range(1, 14)),
        *(f"TP{number}" for number in range(1, 8)),
    }
)
