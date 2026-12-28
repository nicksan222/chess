"""The electrical tests know which of the substitutes in the parts list they cover.

They calculate with the data sheets of the approved parts. A substitute that is listed here
as not checked needs its own data sheet read, and then a sample tried, before it is ordered.
Resistors and ceramic capacitors are left out: the tests in `pcb/components` read the values
of their named substitutes from the order codes. Nothing reads the lines that begin with "any".
"""

import re

from pcb.board.signals.levels.raspberry_pi import PROCESSORS
from shared.components import (
    BOARD_COMPONENTS,
    RASPBERRY_PI,
    TOUCHSCREEN,
    ComponentSpec,
)

NOT_CHECKED = {
    "AHCT125": {"Diodes 74AHCT125S14-13"},
    "DISPLAY_CONNECTOR": {"Hirose FH34SRJ-18S-0.5SH(50)"},
    # TI SLVSFC9C, section 4 and table 5-1: it differs at two pins. Pin 3 is open here, and
    # pin 4 is an input that accepts the pull-up. But it breaks an overload, not limits it.
    "EFUSE": {"TPS259474LRPWR"},
    "HALL_SENSOR": {"Toshiba TCS40DPR"},
    "LED_CURRENT_SWITCH": {"Diodes AP22653W6-7"},
    "PI_SOCKET": {"Megastar ZX-PM2.54-2-20PY", "Sullins PPPC202LFBN-RC"},
    "SK9822": {"APA102C-5050"},
    "TCA9554": {"NXP PCA9554PW,118"},
    "TOUCH_ESD_ARRAY": {"R+O SRV05-4"},
    "TOUCHSCREEN": {"DFRobot DFR0669"},
    "TVS_20V": {"any SMBJ20A"},
    "USB_C_RECEPTACLE": {"GCT USB4105-GF-A"},
}


def substitutes(product: ComponentSpec) -> set[str]:
    """The names in the parts list, without the shop, the price and the warnings."""
    return {
        re.split(r" \(|, ", text)[0]
        for text in product.sourcing.substitutes
        if not text.startswith("never ")
    }


def test_every_substitute_is_listed() -> None:
    named = {
        product.key: substitutes(product)
        for product in (*BOARD_COMPONENTS, TOUCHSCREEN)
        if not product.key.startswith(("RES_", "CAP_"))
    }
    assert {key: names for key, names in named.items() if names} == NOT_CHECKED


def test_the_level_tables_cover_every_approved_raspberry_pi() -> None:
    covered = {model for processor in PROCESSORS for model in processor.models}
    assert covered == {"Raspberry Pi 3 Model B"} | substitutes(RASPBERRY_PI)
