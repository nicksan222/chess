"""Approved product: DRV5032FADBZR omnipolar Hall sensor (one per square).

The FA version drives its output both high and low, so the expander pin it feeds must
stay an input for the life of the product. Thresholds and 20 Hz rate: TI SLVSDC7H.
SOT-23 over the leads: 2.64 mm across, 3.04 mm along the body.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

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
            Source(
                Distributor.LCSC,
                "C140921",
                139_686,
                LibraryTurn(180, date(2026, 12, 27)),
            ),
            Source(Distributor.DIGIKEY, "296-47765-1-ND", 15_384),
        ),
        (
            "Toshiba TCS40DPR (C150116), only after a magnet test; its package is SOT-23F",
        ),
    ),
)
