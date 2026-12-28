# Power

How the board gets its power, what protects it, and what a measurement still has to
settle.

**Nothing here has been measured.** Every value is calculated or simulated from data
sheets, the approved parts and the routed copper. The [tables below](#the-numbers) are
there to read. [`hardware/pcb/board/power`](../hardware/pcb/board/power) holds the
calculations and simulations behind them.

The tests in [`hardware/pcb/board/tests`](../hardware/pcb/board/tests) hold the figures of the
tables and compare them with the calculations. After a change, correct the tables here too. Run
the tests with `just --justfile hardware/pcb/justfile board-tests`.

## The chain

```text
USB-C socket ─ surge clamp ─ eFuse ─ +5V ─┬─ Raspberry Pi ─ 3.3 V ─ screen, sensors, expanders
                              │           │
                            rocker        └─ LED switch ─ LED_5V ─ 64 LEDs, LED buffer
```

1. **USB-C socket** (J6) on the front edge takes 5 V from the supply.
2. **Input eFuse** (U74) is an electronic switch. It connects the supply to `+5V`, or
   refuses to.
3. **`+5V`** feeds the Raspberry Pi through its header and the LED switch.
4. **LED switch** (U76) connects `+5V` to `LED_5V` when the firmware asks for it.
5. **3.3 V** comes from the Pi's own regulator, through its header pins.

The board converts no voltage and has no battery. It never asks a USB-C supply for more
than 5 V.

Two supplies are approved: the Raspberry Pi 15 W and 27 W USB-C supplies
([15 W](../hardware/shared/components/power_supply.py),
[27 W](../hardware/shared/components/power_supply_27w.py)). Their voltage is a little
above 5 V, which leaves room for the losses on the way.

## What each part protects against

| Part | Why it is there |
|---|---|
| 5.1 kΩ on each CC contact (R20, R21) | A USB-C supply stays off until it sees them. They ask for plain 5 V |
| Surge clamp D1 | Cuts short spikes above 20 V. In normal use it does nothing |
| Small input capacitors (C141, C153) | Calm the input. They stay below the most that USB allows on a socket that is being plugged in |
| eFuse: current limit | Holds a short on the board within the rating of the supply |
| eFuse: over-voltage trip | Switches off when the supply is too high |
| eFuse: slow start | Fills the board's large capacitors slowly, so any USB supply can start it |
| Filter on the over-voltage pin (C144) | The voltage rings when a cable is plugged in. Without the filter that would trip the eFuse |
| LED switch: current limit | Holds a short at the LEDs below the limit of the eFuse, so the Pi keeps running and can report it |
| 47 kΩ pull-down on `LED_EN` (R14) | Keeps the LEDs off until the firmware switches them on |
| LED buffer supplied from `LED_5V` | It cannot drive an LED that has no supply |

The eFuse also blocks current from the board back into the USB socket.

### The rocker

The power rocker carries a small current only. It tells the eFuse to switch on; the
supply current never flows through it.

- A 1 kΩ load (R8) keeps a few milliamperes in the contact, which keeps it clean.
- A capacitor beside the enable pin rides through the bounce of the contact.
- 220 Ω (R19) limits the current if a lead of the rocker touches ground.

The rocker only starts the board when the supply is high enough, and the full load does
not pull it below the switch-off point again.

## LED rail switch

The LEDs are off while the Pi boots, and go off again when the firmware stops. The
firmware switches them in this order:

1. Raise `LED_EN`.
2. Send dark frames while the LED supply rises, then real frames.
3. Ignore `LED_FAULT_N` at first. Filling the LED capacitor holds the switch at its
   limit, which looks like a fault.
4. To switch off, send a dark frame, then lower `LED_EN`.

The times and the largest frame current are in
[`sk9822.py`](../hardware/shared/electronics/sk9822.py). The firmware keeps to them in
[`hardware/leds`](../apps/firmware/src/hardware/leds).

All LEDs at full white would take more than the supply can give. The firmware therefore
scales every frame to a limit, and to a lower one while the supply is weak. See
[host](host.md#leds).

## The numbers

### Limits

| Quantity | Value |
|---|---|
| LED frame current, all white | 1/31: 0.175 A. 2/31: 0.287 A. 3/31: 0.398 A. Full: 3.52 A |
| **Most current of one LED frame** | **0.370 A**, all white a tenth below 3/31. The firmware dims what is above it |
| eFuse limit | 2.26 / 2.57 / 2.82 A (min / typical / max) |
| LED switch limit | 0.547 / 0.607 / 0.676 A |
| Shorted LEDs plus a 3B at peak | 2.17 A, below the eFuse minimum |
| Over-voltage trip / restart | 5.445 to 5.660 V / 4.952 to 5.166 V |
| Rocker on / off threshold | 4.20 to 4.51 V / 3.82 to 4.11 V |
| Start-up current into `+5V` | 0.03 to 0.23 A, 0.10 A typical |

Parts differ, so a limit has a smallest and a largest value. The design uses the end that is
worse for the question:

- A load must stay below the **smallest** limit, or some boards would switch off.
- A fault must be survived at the **largest** limit, because some boards allow that much.

### Voltages

With the brightest LED frame that the firmware allows:

| Supply case | Pi held to 0.75 A | 3B typical, 0.40 A | 3B peak, 1.34 A, no limit | 4B peak, 1.25 A, no limit |
|---|---|---|---|---|
| 5.10 V nominal, cable loss | 4.892 / 4.859 | 4.952 / 4.911 | 4.791 / 4.772 | 4.807 / 4.786 |
| 4.845 V at the plug | 4.723 / 4.691 | 4.759 / 4.719 | 4.663 / 4.644 | 4.672 / 4.651 |
| 4.845 V, cable loss on top | 4.637 / 4.604 | 4.697 / 4.656 | 4.536 / 4.517 | 4.552 / 4.531 |
| 4.743 V, cable loss on top | 4.535 / 4.502 | 4.595 / 4.554 | 4.434 / 4.415 | 4.450 / 4.429 |
| Same, 27 W supply | 4.567 / 4.534 | 4.618 / 4.577 | 4.481 / 4.462 | 4.494 / 4.473 |

Each cell holds two values: the voltage at the Pi, and at the LED that is farthest from the
supply. Rows are supplies, columns are the load of the Pi. The boot settings hold a Pi to the
first column.

- Every resistance on the way is at its upper limit. The table shows the low end of what
  to expect.
- "Cable loss" rows subtract the loss of the supply's own cable. The product brief does
  not say whether its voltage counts before or after the cable, so the table shows both.
- The lowest rows add every tolerance in the brief of the supply.

Two floors decide whether a cell is good:

| Floor | What happens below it |
|---|---|
| 4.63 V at the Pi | The Pi reports low voltage. The Zero 2 W has no detector and reports nothing |
| 4.5 V at the LEDs | The LEDs and their buffer are outside their data sheets. Colours may be wrong |

## What happens when something goes wrong

| Case | What the board does |
|---|---|
| **Weak supply or long cable** | The Pi reports low voltage. The firmware lowers the LED limit and shows "weak supply" |
| **Weak supply and a Pi at full processor load** | The LEDs can fall below their minimum. The boot settings lower the processor speed to prevent this |
| **Short at the LEDs** | The LED switch limits the current and reports a fault. The Pi keeps running |
| **Short on `+5V`** | The eFuse limits the current, switches off, and tries again by itself |
| **Supply above its tolerance** | The eFuse switches off. It switches on again only at a lower voltage, which a good supply may not reach. Unplug the cable to restart |
| **Wrong charger that puts up to 20 V on the plug** | The eFuse stays off, so the Pi and the LEDs never see it. The eFuse and its enable pin withstand it |
| **Charger with less current** | The board starts, because starting takes less than any USB supply must give. Under load it behaves like a weak supply |
| **Cable plugged in while the rocker is on** | The input rings for a moment, below the rating of the eFuse, and the board starts |

The substitute in [`efuse.py`](../hardware/shared/components/efuse.py) differs in one point:
after an overload it stays off until the supply is unplugged.

**Never power the Pi through its own USB port while it is fitted to the board.** Its 5 V
is joined to `+5V`, so that supply would feed the whole board without the eFuse.

## Open risk: a supply that is too high

A supply at the top of its tolerance puts more on dark LEDs than their recommended
maximum, though less than their absolute maximum: about 5.33 V, against 5.3 V and 5.5 V. The
eFuse does not close this gap:

- Its highest trip point, 5.660 V, is above the absolute maximum of the LEDs.
- Its lowest trip point, 5.445 V, is just below the highest voltage that the supply's brief
  allows, 5.46 V. The board could switch off with such a supply.

Measure a real supply before boards are ordered.

## Copper

Every generation calculates the voltage loss of the supplies in the routed copper and
fails above a limit. It also compares the copper with the values that the power
calculations use, so the two cannot drift apart. The limits are in
[`copper_checks.py`](../hardware/pcb/board/copper_checks.py). The results are in the
[log of each generation](../hardware/pcb/generated/generation.log).

## What a bench test must settle

The estimates behind the calculations are listed in
[engineering assumptions](pcb-assumptions.md), each with the measurement that would disprove
it. [Bring-up](bring-up.md) has the steps.
