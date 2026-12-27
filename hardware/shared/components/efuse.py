"""Approved product: TI TPS259470ARPWR eFuse (input protection).

TI SLVSFC9C: 2.7-23 V, IN withstands -15 V, true reverse-current blocking, adjustable
over-voltage and enable thresholds, auto-retry after a fault, controlled start-up current.
RPW0010A package: 1.9-2.1 mm square, at most 1.0 mm high.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .spec import part

EFUSE = part(
    "EFUSE",
    "2.7-23 V 5.5 A eFuse, reverse blocking, OVLO, auto-retry",
    "VQFN-HR-10 RPW 2x2 mm",
    "Texas Instruments",
    "TPS259470ARPWR",
    (2.0, 2.0, 1.0),
    "https://www.ti.com/lit/ds/symlink/tps25947.pdf",
    envelope_mm=(2.1, 2.1, 1.0),
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # TI and DigiKey say so, with none in stock.
        (
            Source(
                Distributor.LCSC, "C3662799", 13_751, LibraryTurn(0, date(2026, 12, 27))
            ),
        ),
        (
            "TPS259474LRPWR (C2864845, DigiKey 40,786) on the same land; it stays off after an overload until power is cycled",
        ),
    ),
)
