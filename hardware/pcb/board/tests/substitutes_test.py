"""Every substitute of a part on the circuit board is sorted here by what stands behind it.

`Sourcing.substitutes` has the rule for fitting one. The electrical tests calculate with the data
sheets of the approved parts, and with those of the substitutes where `CALCULATED` says so. This
file only holds that both lists are complete: a new substitute fails here until somebody sorts
it. No test can tell whether its sheet was read, or read rightly.

Left out are the parts of the case and what is bought ready-made, such as the rocker with its lead,
the screen, the memory card and the magnets. Nothing here notices a new substitute of those.

Resistors and ceramic capacitors are left out too: the tests in `pcb/components` read the values
of their named substitutes from the order codes. A line that begins with "any" names no part. It
describes one, and whoever buys it has to compare.
"""

import re

from pcb.board.signals.levels.raspberry_pi import PROCESSORS
from shared.components import BOARD_COMPONENTS, CAP_470U, RASPBERRY_PI, ComponentSpec

# A test calculates with those figures of their sheets on which the circuit depends most. It
# may prove that the part fits only on a condition, which then stands in the part's file.
CALCULATED = {
    # `input_switch_window_test.py` and `rocker_threshold_test.py`.
    "DUAL_COMPARATOR": {"ST LM393ADT", "ST LM393DT", "onsemi LM393DR2G"},
    "SHUNT_REFERENCE": {"Diodes TLV431BFTA", "TI TLV431BCDBZR"},
    # `piece_field_test.py`: the magnet of a piece at its weakest and at its strongest.
    "HALL_SENSOR": {
        "Diodes AH1912-W-7",
        "TI TMAG5231C1DQDBZR",
        "Toshiba TCS40DPR",
    },
    # `power/input_switch.py` and `power/switch_model.py` take the worse figure of both sheets.
    "INPUT_TRANSISTOR": {"Vishay SQ4401CEY-T1_GE3"},
    # `led_startup_test.py`: the start of the LED supply.
    "LED_CURRENT_SWITCH": {"Diodes AP22653W6-7"},
    # `shared/components/screen_fuse.py` has the widest limits of all of them, and
    # `shared/tests/test_components.py` compares those with every sheet.
    "SCREEN_FUSE": {
        "BHFUSE BSMD1206-020-30V",
        "Bourns MF-NSMF020X-2",
        "FUZETEC FSMD020-1206-R",
        "TECHFUSE nSMD020-30V",
        "any 1206 resettable fuse with 0.20 A hold current",
    },
}

# No test calculates the circuit with their electrical limits. That they fit rests on somebody who
# read their sheets. At most a single figure is calculated, such as the current of the SK9822-A in
# `led_current_test.py`. `pcb/components/library_drawing_test.py` compares the pads of those with
# an LCSC code.
READ_ONLY = {
    "AHCT125": {"Diodes 74AHCT125S14-13", "onsemi MC74VHCT125ADR2G"},
    "CAP_470U": {
        "Chinsan RF1C471MP308B5E",
        "Panasonic EEU-FR1C471",
        "any 470 uF 16 V electrolytic for 105 C",
    },
    "DISPLAY_CONNECTOR": {
        "Kinghelm KH-2.54PH90-1X14P-L13.8",
        "Wurth 61301411021",
        "XFCN PZ254R-11-14P",
        "any 1 x 14 right-angle header",
    },
    "PI_SOCKET": {
        "Harwin M20-7832042",
        "Megastar ZX-PM2.54-2-20PY",
        "Sullins PPPC202LFBN-RC",
        "any 2 x 20 socket with gold contacts",
    },
    "PNP_TRANSISTOR": {"Diodes MMBT3906-7-F", "Nexperia MMBT3906,215"},
    "ROCKER_HEADER": {"Megastar ZX-XH2.54-2PZZ", "XUNPU WAFER-XH2.54-2PZZ"},
    "SIGNAL_DIODE": {"Semtech 1N4148W", "Vishay 1N4148W-HE3-08"},
    "SK9822": {"LED COLOR HD107S 5050", "SK9822-A"},
    "TCA9554": {"Diodes PI4IOE5V9554LEX", "NXP PCA9554PW,118"},
    "TOUCH_BUS_MOSFET": {
        "R+O BSS138",
        "any BSS138 in SOT-23 with the gate at pin 1",
        "onsemi BSS138",
    },
    "TOUCH_ESD_ARRAY": {"R+O SRV05-4"},
    "TVS_20V": {"any SMBJ20A"},
    "USB_C_RECEPTACLE": {
        "G-Switch GT-USB-7010ASV",
        "GCT USB4105-GF-A",
        "XKB U262-161N-4BVC11",
    },
}


def substitutes(product: ComponentSpec) -> set[str]:
    """The names in the parts list, without the shop, the price and the warnings."""
    return {
        re.split(r" \(|, |: ", text)[0]
        for text in product.sourcing.substitutes
        if not text.startswith("never ")
    }


def test_every_substitute_is_sorted() -> None:
    named = {
        product.key: substitutes(product)
        for product in BOARD_COMPONENTS
        if not product.key.startswith(("RES_", "CAP_")) or product is CAP_470U
    }
    assert {key: names for key, names in named.items() if names} == {
        **CALCULATED,
        **READ_ONLY,
    }


def test_the_level_tables_cover_every_approved_raspberry_pi() -> None:
    covered = {model for processor in PROCESSORS for model in processor.models}
    assert covered == {"Raspberry Pi 4 Model B"} | substitutes(RASPBERRY_PI)
