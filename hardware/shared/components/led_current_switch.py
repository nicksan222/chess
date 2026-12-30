"""Approved product: TI TPS2553DBVR current-limited switch for the LED rail.

It turns `LED_5V` on when LED_EN is high and limits the LED current, so a shorted LED
cannot pull the Pi's supply down. It retries by itself and reports a fault on an
open-drain pin (TI SLVS841). SOT-23-6 over the leads: 3.0 mm across, 3.05 mm along.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

LED_CURRENT_SWITCH = part(
    "LED_CURRENT_SWITCH",
    "Current-limited 5 V power switch, active-high enable, auto-retry",
    "SOT-23-6",
    "Texas Instruments",
    "TPS2553DBVR",
    (2.9, 1.6, 1.45),
    "https://www.ti.com/lit/ds/symlink/tps2553.pdf",
    envelope_mm=(3.0, 3.05, 1.45),
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (Source(Distributor.LCSC, "C55266", 24_579),),
        (
            (
                "Diodes AP22653W6-7, only after a start-up test into 470 uF: stands 6.0 V instead of "
                "7 V, recommended up to 5.5 V; 109,634 at DigiKey"
            ),
            "never TPS2552, TPS2553-1 or AP22653A: wrong enable polarity, or they stay off after a fault",
        ),
    ),
)
