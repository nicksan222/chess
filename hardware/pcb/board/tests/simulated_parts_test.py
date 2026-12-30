"""The simulations of the supply must describe the parts that the board really carries.

Thresholds, reaction times and curves come from the data sheets of these parts and stand in the
modules of `board/power`. Values that the contract states, such as 47 kohm, are read from it.
"""

from shared.dimensions import STRIP_PLACEMENTS
from shared.electronics.references import ComponentReference as Ref

# Each part whose data sheet a model relies on, by the start of its part number.
MODELLED = {
    Ref.INPUT_TVS: "SMBJ20A",  # usb_input: clamp voltage
    Ref.INPUT_DAMPING: "CRCW1206",  # input_damping: pulse curve
    Ref.INPUT_CAPACITOR: "CL21A475KAQNNN",  # ceramic_bias
    Ref.ROCKER_FILTER: "CL21A475KAQNNN",
    Ref.COMPARATOR_SUPPLY: "CL21A475KAQNNN",
    Ref.WAIT_CAPACITOR: "CL21A475KAQNNN",
    Ref.FIVE_VOLT_CERAMIC_1: "CL21A106KAYNNN",
    Ref.FIVE_VOLT_CERAMIC_2: "CL21A106KAYNNN",
    Ref.FIVE_VOLT_CERAMIC_3: "CL21A106KAYNNN",
    Ref.LED_SWITCH_INPUT: "CL21A106KAYNNN",
    Ref.FIVE_VOLT_BULK: "16ZLH470MEFC8X11.5",  # led_startup, supply_faults: resistance
    Ref.LED_BULK: "16ZLH470MEFC8X11.5",
    Ref.INPUT_SWITCH: "DMP4015SSS-13",  # input_switch, switch_model
    Ref.GATE_CLAMP: "MMBT3906LT1G",
    Ref.INPUT_COMPARATOR: "LM393B",
    Ref.INPUT_REFERENCE: "TLV431B",
    Ref.COMPARATOR_DIODE: "1N4148W",
    Ref.OVERVOLTAGE_WAIT_DIODE: "1N4148W",
    Ref.LED_SWITCH: "TPS2553D",  # led_supply, running_board
}


def modelled(reference: Ref, part_number: str) -> bool:
    return part_number.startswith(MODELLED[reference])


def test_every_model_belongs_to_the_approved_part() -> None:
    placed = {ref: STRIP_PLACEMENTS[ref].part for ref in MODELLED}
    others = {
        ref.name: part and part.mpn
        for ref, part in placed.items()
        if part is None or not modelled(ref, part.mpn)
    }
    assert others == {}


def test_another_part_is_noticed() -> None:
    assert not modelled(Ref.INPUT_TVS, "SMBJ12A")
    assert not modelled(Ref.INPUT_DAMPING, "RC1206FR-071RL")
    # The LM393 without the B has more than twice the offset.
    assert not modelled(Ref.INPUT_COMPARATOR, "LM393DR2G")
