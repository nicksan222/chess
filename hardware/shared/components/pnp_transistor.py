"""Approved product: onsemi MMBT3906LT1G, the PNP transistor that turns the input switch off.

onsemi MMBT3906LT1/D Rev. 11: 40 V, 200 mA, 5 V between base and emitter, a gain of at least
60 at 0.1 mA. SOT-23 over the leads: 2.64 mm across, 3.04 mm along and 1.11 mm high.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

PNP_TRANSISTOR = part(
    "PNP_TRANSISTOR",
    "PNP transistor, 40 V, 200 mA",
    "SOT-23-3",
    "onsemi",
    "MMBT3906LT1G",
    (2.9, 1.3, 1.0),
    lcsc_datasheet("2919ef50b979489aaaa8c3a43863cc63", "C53444"),
    envelope_mm=(2.64, 3.04, 1.11),
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C53444", 292_050),
            Source(Distributor.DIGIKEY, "MMBT3906LT1GOSCT-ND", 1_375_640),
        ),
        (
            "Nexperia MMBT3906,215 (C75549): the same pins and limits",
            "Diodes MMBT3906-7-F (C82762): the same pins and limits",
        ),
    ),
)
