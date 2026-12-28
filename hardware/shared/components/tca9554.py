"""Approved product: TCA9554PWR I2C GPIO expander (one per Hall bank).

TSSOP-16 (PW): 5.0 mm body, 6.6 mm over the leads at most, 0.65 mm pitch (TI SCPS233E).
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .spec import part

TCA9554 = part(
    "TCA9554",
    "8-bit I2C GPIO expander with input pull-ups",
    "TSSOP-16 0.65 mm",
    "Texas Instruments",
    "TCA9554PWR",
    (5.0, 4.4, 1.2),
    "https://www.ti.com/lit/ds/symlink/tca9554.pdf",
    envelope_mm=(6.6, 5.1, 1.2),
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (
            Source(
                Distributor.LCSC, "C477924", 4_063, LibraryTurn(0, date(2026, 12, 27))
            ),
            Source(Distributor.DIGIKEY, "296-30135-1-ND", 10_051),
        ),
        (
            "NXP PCA9554PW,118 (C17230), with library turn 270 because JLCPCB draws it a quarter turn away",
            'never an "A" version: it answers at 0x38 to 0x3F, not 0x20 to 0x27',
        ),
    ),
)
