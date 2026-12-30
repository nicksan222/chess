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
USB-C socket ─ surge clamp ─ input switch ─ +5V ─┬─ Raspberry Pi ─ 3.3 V ─ sensors, expanders
                                  │              ├─ fuse F1 ─ screen
                                rocker           └─ LED switch ─ LED_5V ─ 64 LEDs, LED buffer
```

1. **USB-C socket** (J6) on the front edge takes 5 V from the supply.
2. **Input switch** (Q3) connects the supply to `+5V`, or refuses to. It is a transistor that
   carries the whole current. The small parts around it decide when it may close.
3. **`+5V`** feeds the Raspberry Pi through its header, the LED switch and the screen.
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
| Input capacitor (C141) | Calms the input. It stays below the most that USB allows on a socket that is being plugged in |
| 1 Ω in series with C141 (R33) | The cable and C141 ring when a source is plugged in. The resistor takes the energy out |
| Input switch Q3 with its [control](#the-input-switch) | Switches off while the supply is too high or too low, and after a short |
| LED switch: current limit | Holds a short at the LEDs far below the rating of the supply, so the Pi normally keeps running and can report it |
| Resettable fuse F1 in front of the screen | Opens when the ribbon of the screen is plugged one pin off and 5 V meet its ground: typically within some tenths of a second, by the average curve in its data sheet. Up to then the short may pull `+5V` down, and the Pi may start again |
| 47 kΩ pull-down on `LED_EN` (R14) | Keeps the LEDs off until the firmware switches them on |
| LED buffer supplied from `LED_5V` | It cannot drive an LED that has no supply |

Nothing on the board limits the current into `+5V` as long as `+5V` stays up. There the supply is
the limit, see [below](#what-happens-when-something-goes-wrong).

### The input switch

Every part of it is a common one that several makers sell with the same pins.

- **The transistor** (Q3) closes when its gate goes to ground. A resistor (R45) pulls the gate
  down. A capacitor (C162) makes that slow, so that `+5V` rises gently and the large capacitors do
  not overload the supply.
- **A small transistor** (Q4) holds the gate at the supply, which keeps the switch open. It works
  within microseconds.
- **Two comparators** in one chip (U80) command Q4. One sees a supply that is too high, the other
  one that is too low or a rocker that is off. Both compare with a reference of 1.24 V (U81).
- **A wait of about half a second** (C161) comes before every start. A plug that still rings, or a
  source of 20 V, therefore always finds the switch open. The same wait lets Q3 cool down between
  two tries on a short.
- **A small store** (C160) feeds the comparators while a short pulls the supply down, so that they
  can still open the switch.

It closes again by itself about half a second after the supply is good. After a supply that was
too high or too low nobody has to unplug anything. After a short, unplug the cable and find the
cause.

**Do not fit just any transistor with the same pins** as Q3. One with a threshold below 1.5 V
closes so suddenly that the start pulls the supply down, and the board switches off again. One
with a small chip gets too hot in the short tries that follow a short on `+5V`. The types that fit
are listed in
[`input_transistor.py`](../hardware/shared/components/input_transistor.py).

### The rocker

The power rocker carries a small current only. It tells the input switch to close; the
supply current never flows through it.

- A 1 kΩ load (R8) keeps a few milliamperes in the contact, which keeps it clean. It is a
  0.5 W part, because a wrong source of 20 V heats it for as long as it stays plugged in.
- A capacitor (C164) keeps the board on when a knock opens the contact for a moment.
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
| LED switch limit | 0.547 / 0.607 / 0.676 A (min / typical / max) |
| Shorted LEDs plus a 3B at peak | 2.17 A, of the 3 A that the smaller supply gives |
| The same with a 5 at peak | 3.18 A, more than that |
| Over-voltage trip | 5.527 to 5.706 V |
| Supply that starts / stops the board | 4.18 to 4.44 V / 3.73 to 3.96 V |
| Peak from the supply while the board starts | 2.1 to 3.2 A, 2.6 A typical, for some milliseconds |

The LED currents count 21 mA for each colour, the most that any sheet of the LED's maker allows.

Parts differ, so a limit has a smallest and a largest value. The design uses the end that is
worse for the question:

- A good supply must stay below the **smallest** trip point, or some boards would switch off.
- A fault must be survived at the **largest** limit, because some boards allow that much.

### Voltages

With the brightest LED frame that the firmware allows:

| Supply case | Pi held to 0.75 A | 3B typical, 0.40 A | 3B peak, 1.34 A, no limit | 4B peak, 1.25 A, no limit |
|---|---|---|---|---|
| 5.10 V nominal, cable loss | 4.922 / 4.886 | 4.973 / 4.931 | 4.837 / 4.811 | 4.850 / 4.823 |
| 4.845 V at the plug | 4.754 / 4.718 | 4.781 / 4.738 | 4.708 / 4.683 | 4.715 / 4.688 |
| 4.845 V, cable loss on top | 4.667 / 4.631 | 4.718 / 4.676 | 4.582 / 4.556 | 4.595 / 4.568 |
| 4.743 V, cable loss on top | 4.565 / 4.529 | 4.616 / 4.574 | 4.480 / 4.454 | 4.493 / 4.466 |
| Same, 27 W supply | 4.597 / 4.561 | 4.639 / 4.597 | 4.526 / 4.501 | 4.537 / 4.510 |

Each cell holds two values: the voltage at the Pi, and at the LED that is farthest from the
supply. Rows are supplies, columns are the load of the Pi. The boot settings are meant to hold a
Pi to the first column. For a Pi 5 nobody has shown that they do, so it has a table of its own.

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

### Raspberry Pi 5

It takes more than the others. These are its maker's figures. The boot settings hold it to the
lowest clock that its maker supports, and nobody has published the current at that clock.

| Load of the Pi 5 | Pi | Whole board | 5.10 V supply | 4.74 V supply |
|---|---|---|---|---|
| Idle | 0.59 A | 1.11 A | 4.946 / 4.907 | 4.589 / 4.550 |
| Every core busy, hot and slowed down | 1.33 A | 1.85 A | 4.838 / 4.812 | 4.481 / 4.455 |
| Every core busy, with a fan | 1.98 A | 2.50 A | 4.744 / 4.730 | 4.387 / 4.373 |
| Highest peak | 2.35 A | 2.87 A | 4.690 / 4.683 | 4.333 / 4.326 |

The second row is a Pi without a cooler that had become too hot and slowed itself down. The third
one is a cooled Pi at full clock, its fan included. A Pi 5 with a heat sink and the clock of the
boot settings lies somewhere below the third row.

The whole board includes the brightest LED frame. The last two columns hold the voltages of the
table above, for its first and its fourth row. No part of the board limits a Pi 5 at its peak: the
supply does. A good supply for 3 A feeds even the peak. A weak one only feeds an idle Pi 5 without
dropping the LEDs below their floor. If the LEDs are shorted as well, the smaller supply can be
asked for more than it gives, and the board may start again.

### Highest and lowest moments

Simulated, or calculated where nothing moves. The worst parts are combined, and the cable has an
assumed inductance of 0.05 to 2 µH.

| Moment | Result | Limit |
|---|---|---|
| Cable plugged in, highest supply with ripple | 9.8 V at the input switch | 36 V, comparators |
| Supply runs away | 5.97 V on `+5V` | 6.0 V, Raspberry Pi 4B |
| Supply runs away, LEDs on | **5.74 V** on `LED_5V` | 5.5 V, LEDs |
| Supply jumps to 20 V | **15.0 V** on `+5V`, **48 V** across Q3 | 6.0 V, Raspberry Pi 4B; 7 V, chips on `+5V`; 40 V, Q3 |
| Dark LEDs, highest supply | 5.446 V, with ripple **5.506 V** | 5.5 V, recommended 5.3 V |
| Farthest LED, lowest 15 W supply with ripple | **4.469 V** | 4.5 V |
| Farthest LED, lowest 27 W supply with ripple | 4.501 V | 4.5 V |
| Short at the LEDs | `+5V` below 4.40 V for 8 µs, except in [rare cases](#what-happens-when-something-goes-wrong) | 100 µs, assumed |
| Short on `+5V` | 27 V at the input switch | 36 V, comparators |
| Short on `+5V` that stays, 15 W supply | Q3 up to 106 °C, with typical parts 78 °C | 150 °C |
| Short on `+5V` that stays, 27 W supply | Q3 up to 144 °C, with typical parts 87 °C | 150 °C |
| Live source of 20 V plugged in | 26.6 V at the input switch | 36 V, comparators |
| Source of 20 V, rocker closed | 0.27 W in R8 | 0.5 W |

A bold result is outside its limit. The one at the farthest LED needs a supply that uses up every
tolerance of its brief: this LED may then show a wrong colour for a moment, and the Pi reports the
low voltage. The other three need a supply that is at the top of its tolerance, or that fails.

A supply that fails lifts `+5V` above the trip point until the switch has opened. A change of at
most 30 V in a millisecond, as USB Power Delivery allows, leaves the Pi just below the 6.0 V of
the 4B, even if C1 is worn out and at -10 °C at the same time. No limit is published for the 3B
and the Zero 2 W.

**A faster jump can destroy the Pi, the other chips on `+5V` and Q3 itself.** Only a broken supply
does that. The table has a jump from 5 V to 20 V within 5 µs. A higher or faster one is worse. If
Q3 has become a short, nothing guards the board any more. The 7 V in that row hold for the approved
chips. The substitute of the LED switch stands no more than the Pi, 6.0 V.

The results take the typical reaction time of the comparators, because their sheet has no other.
They take no Pi as a load, which would lower the peak. For the LEDs see the
[open risk](#open-risk-a-supply-that-is-too-high) below.

## What happens when something goes wrong

| Case | What the board does |
|---|---|
| **Weak supply or long cable** | The Pi reports low voltage. The firmware lowers the LED limit and shows "weak supply" |
| **Weak supply and a Pi at full processor load** | The LEDs can fall below their minimum. The boot settings lower the processor speed to prevent this |
| **Short at the LEDs** | The LED switch limits the current and reports a fault. The voltage at the Pi dips for some microseconds. With the normal 5.10 V the Pi keeps running, except in rare cases. Then, and with a high supply, the whole board may switch off for half a second, as told below the table |
| **Short on `+5V`** | The input switch opens within microseconds. It then tries again about three times a second, until the short is gone. Each try heats Q3, but by the simulation **it stays below its limit with both approved supplies**, as told below the table. Unplug the cable all the same: nobody has measured it, and the cause of the short may get hot |
| **Overload that leaves `+5V` up** | **Only the supply limits it.** A defective Pi or something plugged into its USB ports can take 3 A from the 15 W supply, and up to 5 A from the 27 W supply. The board does not notice. It is made for 3 A, and at 5 A its narrow places and contacts get hot. The input switch opens only when the supply gives way and its voltage falls below the stop point |
| **Supply above its tolerance** | The input switch opens, and closes again by itself about half a second after the supply is good |
| **USB-C charger for more than 5 V** | It starts at 5 V and only gives more when asked. The board never asks |
| **Source that is already far above 5 V, up to 20 V, when it is plugged in** | The input switch stays open, so the Pi and the LEDs never see it. The input rings for a moment, within the rating of every part. The source may stay plugged in. Nobody has measured it, so do not try it on purpose |
| **Charger with less current** | It gives way for some milliseconds while the board starts. The board then starts at the first or the second try. Under load it behaves like a weak supply. Some chargers switch off instead |
| **Q3 breaks and becomes a short** | The rocker no longer switches the board off, and **nothing guards against a supply that is too high**. Unplug the cable and replace Q3 |
| **Q4, U80 or U81 breaks** | The board stays off, or the rocker no longer switches it off, or it no longer notices a high supply. The [table of the thresholds](bring-up.md#where-the-board-switches-on-and-off) shows which |
| **C141 breaks and becomes a short** | R33 then lies across the supply, in front of the input switch and the rocker. It gets far too hot, also with the rocker off. Unplug the cable at once |
| **Cable plugged in while the rocker is on** | The input rings for a moment, below the rating of every part, and the board starts half a second later |

**How hot Q3 gets in a short on `+5V`** depends on what the supply gives into it, and no document
of the supplies says that. The highest figures of the table are pessimistic on purpose: they mix
the worse values of both transistors that fit, and no real part has them all. Each of the two on
its own stays cooler. The [assumptions](pcb-assumptions.md#supply-and-cable) have the figures, and
say for which supplies they hold.

By the calculation, a supply at the top of its tolerance does not switch the board off. That margin
is small: 5.517 V at the highest point of its ripple, against the lowest trip point of 5.527 V. The
reference U81 may use it up, as the [assumptions](pcb-assumptions.md#supply-and-cable) say. The
board would then switch off for about half a second, and the Pi would start again.

Two of the substitutes for U80 trip earlier still. Their file,
[`dual_comparator.py`](../hardware/shared/components/dual_comparator.py), allows them only after a
[measurement of the supply](bring-up.md#supply-voltage). With them a short at the LEDs may switch the
board off in a few more cases, see below.

**A large load that goes away all at once can switch the board off** if the supply is that high.
The current that still flows in the cable lifts the input for a moment, and the comparator takes
that for a supply that is too high. The board is off for about half a second, and the Pi starts
again. A supply of at most 5.3 V, ripple included, leaves enough room for a 3B or a 4B at its
peak, and one of at most 5.2 V for a 5. This counts with the cable of an approved supply. The
normal 5.10 V are below both.

**A short at the LEDs can do the same.** For some microseconds much current flows into it, until
the LED switch limits it. The normal 5.10 V behind the cable of the supply leave enough room, with
one exception: the 27 W supply, a Pi that has little to do, and a C1 that is worn out and at
-10 °C, all at once. The board may then be off for about half a second. In a warm room even 5.3 V
at the plug, ripple included, leave enough room, with every Pi.

These figures leave out what the reference U81 may lose, see the
[assumptions](pcb-assumptions.md#supply-and-cable). If it loses the most that its sheet allows, the
exception also holds for a Pi that works, and in a warm room 5.3 V may be too much for a board with
a worn C1. The same holds with the two substitutes for U80 that need a measurement.

**Never power the Pi through its own USB port while it is fitted to the board.** Its 5 V is joined
to `+5V`, so that supply would feed the whole board without any of these guards. It would also
flow backwards through the input switch, which blocks one way only, and put almost its whole
voltage on the USB-C socket of the board. If a second supply is plugged in there, the two work
against each other.

## Open risk: a supply that is too high

The input switch opens too late to protect the LEDs. Their recommended maximum is 5.3 V, and an
older sheet gives 5.5 V as the absolute maximum:

- A supply at the top of its tolerance puts about 5.446 V on dark LEDs, and with its ripple it
  goes just above the 5.5 V.
- The highest trip point, 5.706 V, is above the absolute maximum. LEDs that are switched on see up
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
