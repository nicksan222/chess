# Power

How the board gets its power, what protects it, and what a measurement still has to
settle.

**Nothing here has been measured.** Every value is calculated or simulated from data
sheets, the approved parts and the routed copper. The [tables below](#the-numbers) are
there to read. [`hardware/pcb/board/power`](../hardware/pcb/board/power) holds the
calculations and simulations behind them.

A [test](../hardware/pcb/board/tests/power_document_test.py) reads this page and compares every
figure with its calculation. After a change it names the rows to correct. Run it with
`just --justfile hardware/pcb/justfile board-tests`.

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
| Input capacitors (C141, C153) | Calm the input. They stay below the most that USB allows on a socket that is being plugged in |
| 1 Ω in series with C141 (R33) | The cable and C141 ring when a source is plugged in. The resistor takes the energy out, so that even a source of 20 V stays within the rating of the eFuse, unless its cable is shorter than about 20 cm |
| eFuse: current limit | Holds a short on the board within the rating of the supply |
| eFuse: over-voltage trip | Switches off when the supply is too high |
| eFuse: slow start | Fills the board's large capacitors slowly, so any USB supply can start it |
| Filter on the over-voltage pin (C144) | The voltage rings when a cable is plugged in. Without the filter that would trip the eFuse. It is small, so that the eFuse still opens in time when a supply runs away |
| LED switch: current limit | Holds a short at the LEDs below the limit of the eFuse, so the Pi keeps running and can report it |
| 47 kΩ pull-down on `LED_EN` (R14) | Keeps the LEDs off until the firmware switches them on |
| LED buffer supplied from `LED_5V` | It cannot drive an LED that has no supply |

The eFuse also blocks current from the board back into the USB socket.

### The rocker

The power rocker carries a small current only. It tells the eFuse to switch on; the
supply current never flows through it.

- A 1 kΩ load (R8) keeps a few milliamperes in the contact, which keeps it clean. It is a
  0.5 W part, because a wrong source of 20 V heats it for as long as it stays plugged in.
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
| LED frame current, all white | 1/31: 0.194 A. 2/31: 0.324 A. 3/31: 0.454 A. Full: 4.10 A |
| **Most current of one LED frame** | **0.370 A**, all white a fifth below 3/31. The firmware dims what is above it |
| The same while the supply is weak | 0.175 A, all white a tenth below 1/31 |
| eFuse limit | 2.26 / 2.57 / 2.82 A (min / typical / max) |
| LED switch limit | 0.547 / 0.607 / 0.676 A |
| Shorted LEDs plus a 3B at peak | 2.17 A, below the eFuse minimum |
| Over-voltage trip / restart | 5.445 to 5.660 V / 4.952 to 5.166 V |
| Rocker on / off threshold | 4.20 to 4.51 V / 3.82 to 4.11 V |
| Start-up current into `+5V` | 0.03 to 0.23 A, 0.10 A typical |

The LED currents count 21 mA for each colour, the most that the sheet of the ordered LED allows.

Parts differ, so a limit has a smallest and a largest value. The design uses the end that is
worse for the question:

- A load must stay below the **smallest** limit, or some boards would switch off.
- A fault must be survived at the **largest** limit, because some boards allow that much.

### Voltages

With the brightest LED frame that the firmware allows:

| Supply case | Pi held to 0.75 A | 3B typical, 0.40 A | 3B peak, 1.34 A, no limit | 4B peak, 1.25 A, no limit |
|---|---|---|---|---|
| 5.10 V nominal, cable loss | 4.899 / 4.863 | 4.956 / 4.914 | 4.802 / 4.776 | 4.817 / 4.790 |
| 4.845 V at the plug | 4.730 / 4.694 | 4.764 / 4.721 | 4.674 / 4.648 | 4.682 / 4.655 |
| 4.845 V, cable loss on top | 4.644 / 4.608 | 4.701 / 4.659 | 4.547 / 4.521 | 4.562 / 4.535 |
| 4.743 V, cable loss on top | 4.542 / 4.506 | 4.599 / 4.557 | 4.445 / 4.419 | 4.460 / 4.433 |
| Same, 27 W supply | 4.573 / 4.537 | 4.622 / 4.580 | 4.492 / 4.466 | 4.504 / 4.477 |

Each cell holds two values: the voltage at the Pi, and at the LED that is farthest from the
supply. Rows are supplies, columns are the load of the Pi. The boot settings hold a Pi to the
first column.

- Every resistance on the way is at its upper limit. The table shows the low end of what
  to expect.
- "Cable loss" rows subtract the loss of the supply's own cable. The product brief does
  not say whether its voltage counts before or after the cable, so the table shows both.
- The lowest rows add every tolerance in the brief of the supply.
- The ripple of the supply is not in the table. The brief allows 0.120 V between its lowest and
  its highest point, so every value can be 0.060 V lower or higher for a moment.

Two floors decide whether a cell is good:

| Floor | What happens below it |
|---|---|
| 4.63 V at the Pi | The Pi reports low voltage. The Zero 2 W has no detector and reports nothing |
| 4.5 V at the LEDs | The LEDs and their buffer are outside their data sheets. Colours may be wrong |

### Highest and lowest moments

Simulated, or calculated where nothing moves. The worst parts are combined, and the cable has an
assumed inductance of 1 µH.

| Moment | Result | Limit |
|---|---|---|
| Cable plugged in, highest supply with ripple | 6.0 V at the eFuse | 28 V |
| Supply runs away | 5.97 V on `+5V` | 6.0 V, Raspberry Pi 4B |
| Supply runs away, LEDs on | **5.74 V** on `LED_5V` | 5.5 V, LEDs |
| Supply jumps faster than USB allows | **6.61 V** on `+5V` | 6.0 V, Raspberry Pi 4B; 7 V, chips on `+5V` |
| Dark LEDs, highest supply | 5.435 V, with ripple 5.495 V | 5.5 V, recommended 5.3 V |
| Farthest LED, lowest 15 W supply with ripple | **4.446 V** | 4.5 V |
| Farthest LED, lowest 27 W supply with ripple | **4.477 V** | 4.5 V |
| Short at the LEDs | `+5V` below 4.40 V for 81 µs | 100 µs, assumed |
| Short on `+5V` | 10.0 V at the eFuse, then 2.82 A from the supply | 28 V, 3 A |
| Live source of 20 V plugged in | 25.5 V at the eFuse | 28 V |
| Source of 20 V, rocker closed | 0.27 W in R8 | 0.5 W |

A bold result is outside its limit. The two at the farthest LED need a supply that uses up every
tolerance of its brief: these LEDs may then show a wrong colour for a moment, and the Pi reports
the low voltage. The other two need a supply that fails.

Such a supply lifts `+5V` above the trip point until the eFuse has opened. A change of at most 30 V
in a millisecond, as USB Power Delivery allows, leaves the Pi below the 6.0 V of the 4B even if C1
is worn out and at -10 °C at the same time. No limit is published for the 3B and the Zero 2 W. A
faster jump exceeds it. Both results take the typical reaction times of the eFuse, because its sheet
has no others: if the over-voltage trip took twice as long, `+5V` would just reach the 6.0 V. They
take no Pi as a load, which would lower the peak. For the LEDs see the
[open risk](#open-risk-a-supply-that-is-too-high) below.

## What happens when something goes wrong

| Case | What the board does |
|---|---|
| **Weak supply or long cable** | The Pi reports low voltage. The firmware lowers the LED limit and shows "weak supply" |
| **Weak supply and a Pi at full processor load** | The LEDs can fall below their minimum. The boot settings lower the processor speed to prevent this |
| **Short at the LEDs** | The LED switch limits the current and reports a fault. The voltage at the Pi dips for a moment that it should ride through. Raspberry Pi does not say how long it can |
| **Short on `+5V`** | The eFuse opens within a microsecond, limits the current, switches off, and tries again by itself. With a high supply or a cable of about 3 m it can stay off until the cable is unplugged |
| **Supply above its tolerance** | The eFuse switches off. It switches on again only at a lower voltage, which a good supply may not reach. Unplug the cable to restart |
| **USB-C charger for more than 5 V** | It starts at 5 V and only gives more when asked. The board never asks |
| **Source that is already far above 5 V, up to 20 V, when it is plugged in** | The eFuse stays off, so the Pi and the LEDs never see it. The input rings for a moment, and R33 keeps the peak within the rating of the eFuse. With a cable shorter than about 20 cm the voltage changes faster than the eFuse allows. Nobody has measured it, so do not try it on purpose |
| **Charger with less current** | The board starts, because starting takes less than any USB supply must give. Under load it behaves like a weak supply |
| **C141 breaks and becomes a short** | R33 then lies across the supply, in front of the eFuse and the rocker. It gets far too hot, also with the rocker off. Unplug the cable at once |
| **Cable plugged in while the rocker is on** | The input rings for a moment, below the rating of the eFuse, and the board starts |

The substitute in [`efuse.py`](../hardware/shared/components/efuse.py) differs in one point:
after an overload it stays off until the supply is unplugged.

**A supply near the top of its tolerance can switch the board off.** The lowest trip point,
5.445 V, is just below the highest voltage that the brief of the supply allows, 5.46 V. Some tenths
of a volt below that a pulse of some microseconds is enough. The cable causes one after a short at
the LEDs or on `+5V`, and when the whole load vanishes at once. The board then stays off until the
cable is unplugged. At the nominal 5.10 V none of them trips the eFuse on the cable of an approved
supply. On another cable of about 3 m a short can.

**Never power the Pi through its own USB port while it is fitted to the board.** Its 5 V
is joined to `+5V`, so that supply would feed the whole board without the eFuse.

## Open risk: a supply that is too high

The eFuse opens too late to protect the LEDs. Their recommended maximum is 5.3 V, and an older sheet
gives 5.5 V as the absolute maximum:

- A supply at the top of its tolerance puts about 5.435 V on dark LEDs, and with its ripple it
  almost reaches the 5.5 V.
- The highest trip point, 5.660 V, is above the absolute maximum. LEDs that are switched on see up
  to 5.74 V for a moment when a supply runs away, and more when it jumps.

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
