"""Approved product: DRV5032FADBZR omnipolar Hall sensor (one per square).

The FA version drives its output both high and low, so the expander pin it feeds must
stay an input for the life of the product. Thresholds and 20 Hz rate: TI SLVSDC7H.
SOT-23 over the leads: 2.64 mm across, 3.04 mm along the body.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

HALL_SENSOR = part(
    "HALL_SENSOR",
    "20 Hz omnipolar active-low push-pull Hall-effect sensor",
    "SOT-23-3",
    "Texas Instruments",
    "DRV5032FADBZR",
    (2.92, 1.30, 1.12),
    "https://www.ti.com/lit/ds/symlink/drv5032.pdf",
    envelope_mm=(2.64, 3.04, 1.12),
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (
            Source(Distributor.LCSC, "C140921", 139_686),
            Source(Distributor.DIGIKEY, "296-47765-1-ND", 15_384),
        ),
        (
            (
                "TI TMAG5231C1DQDBZR (C17246618): the newer type of the same maker, a weaker "
                "magnet is enough"
            ),
            (
                "Diodes AH1912-W-7 (C2152988), only after a magnet test: SC-59 on the same land, "
                "a weak magnet passes its limit by 0.1 mT"
            ),
            (
                "Toshiba TCS40DPR (C150116), only after a magnet test: SOT-23F on the same land, "
                "may need 4.4 mT where a weak magnet gives 4.1 mT"
            ),
            "never DRV5032AJ or DRV5032ZE: a weak magnet would not switch the first, and no piece the second",
        ),
    ),
)
