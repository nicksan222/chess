"""The damping resistor of the USB input stands the pulse of a cable plugged in live.

Simulated in ngspice and compared with the pulse curve in the maker's sheet;
`power/input_damping.py` says why the model is harder on the resistor than the board is.
A measurement on the first board has to confirm it.
"""

import pytest

from pcb.board.power.contract import rated_watts, resistance
from pcb.board.power.input_damping import (
    CONTINUOUS_PULSE_WATTS,
    SINGLE_PULSE_WATTS,
    USB_VOLTS_MAX,
    allowed_watts,
    live_plug_pulse,
)
from pcb.board.power.running_board import CABLES_HENRY
from pcb.board.power.supply import CABLE_27W_OHMS, SOCKET_OHMS
from pcb.board.power.usb_input import UsbInput
from pcb.board.power.usb_inrush import WRONG_SUPPLY_VOLTS
from shared.components.power_supply import POWER_SUPPLY_OUTPUT_VOLTS
from shared.electronics.references import ComponentReference as Ref

APPROVED = UsbInput.approved()
# 5 % high.
HIGHEST_WRONG_VOLTS = 1.05 * WRONG_SUPPLY_VOLTS
# Vishay 20035 (2012-06-04), p128 "Single Pulse", curve 1206 of the ordinary CRCW, read a
# little above the line.
ORDINARY_1206_WATTS = ((1e-6, 120.0), (10e-6, 60.0), (100e-6, 25.0))


@pytest.mark.parametrize("henry", CABLES_HENRY)
def test_a_live_plug_stays_within_the_pulse_curve(henry: float) -> None:
    pulse = live_plug_pulse(APPROVED, HIGHEST_WRONG_VOLTS, henry)
    assert pulse.share_of(SINGLE_PULSE_WATTS) < 1
    assert pulse.share_of(ORDINARY_1206_WATTS) > 1


@pytest.mark.parametrize("henry", CABLES_HENRY)
def test_normal_use_does_not_wear_the_resistor_out(henry: float) -> None:
    pulse = live_plug_pulse(APPROVED, USB_VOLTS_MAX, henry)
    assert pulse.share_of(CONTINUOUS_PULSE_WATTS) < 1


def test_a_wrong_supply_may_not_be_plugged_in_every_day() -> None:
    # The shortest cable gives the highest peak.
    pulse = live_plug_pulse(APPROVED, HIGHEST_WRONG_VOLTS, min(CABLES_HENRY))
    assert pulse.share_of(CONTINUOUS_PULSE_WATTS) > 1


def test_a_shorted_input_capacitor_overheats_the_resistor() -> None:
    """A known risk in docs/power.md: nothing on the board switches this off."""
    ohms = resistance(Ref.INPUT_DAMPING).minimum
    amps = POWER_SUPPLY_OUTPUT_VOLTS / (CABLE_27W_OHMS + SOCKET_OHMS + ohms)
    assert amps**2 * ohms > 20 * rated_watts(Ref.INPUT_DAMPING)


def test_the_curve_is_read_as_it_is_drawn() -> None:
    assert allowed_watts(SINGLE_PULSE_WATTS, 0.1e-6) == 840
    assert allowed_watts(SINGLE_PULSE_WATTS, 10e-6) == 330
    # The sheet shows about 650 W at 2 us.
    assert 620 < allowed_watts(SINGLE_PULSE_WATTS, 2e-6) < 650
    with pytest.raises(ValueError, match="the curve ends before"):
        allowed_watts(SINGLE_PULSE_WATTS, 1e-3)
