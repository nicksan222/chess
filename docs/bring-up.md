# Switching on the first board

This page takes one new circuit board from the box to a working product on the bench, in an order
that breaks as little as possible. The second half describes the twelve
[bench checks](#the-twelve-bench-checks) that prove the design. Seven of them come
[before you order](#checks-before-the-boards-are-ordered).

**Nothing has been measured yet.** Every expected value here is calculated from data sheets and
the routed copper. You make the measurements. If a reading does not fit, trust the reading, switch
off and find out why.

The voltages and limits come from the [tables in Power](power.md#the-numbers), which also explains
how the supply works.

## Rules

1. **Supply off, and TP10 at 0 V, before you plug anything in or out.** That includes the Pi, the
   screen and the power switch. Without a load the large capacitor keeps `+5V` up for minutes.
2. **Never power the Pi through its own USB port while it is on the board.** That current goes
   past the board's protection.
3. **Never let a probe touch two pads.** 5 V on the 3.3 V pad destroys the Pi. A ground pad lies
   between them for that reason.
4. **Never go above 5.3 V while the Pi is fitted or the LEDs are on.**
5. **Stop at the first reading outside its range.** Do not go on to the next step.

## What you need

| Tool | For |
|---|---|
| Multimeter that also measures capacitance and has a diode test | Every step |
| Magnifier | Solder joints |
| The power switch with its lead, from the loose parts. One set is enough for all boards | Steps 2 and 3 |
| Bench supply, 0 to 6 V, 3 A, with a current limit | First power |
| USB-C plug with open wires for 5 V and ground | From the bench supply into the board |
| Resistor 1 kΩ | Empties the `+5V` capacitor |
| Resistor 2.7 Ω, 25 W, on something that may get hot | A load of 1.9 A |
| Pin strip of 2 x 5 pins, 2.54 mm, with wires on pins 2, 4, 6 and 9 | Connects the resistors to J1 |
| The approved USB-C supply | From step 4 on |
| Raspberry Pi with a second memory card, the [bench card](#the-bench-card) | Sensors and LEDs |
| The four Pi spacers with their eight screws, a cross-head screwdriver of size 1 and a 5 mm spanner | Step 5 |
| Serial adapter for **3.3 V** | Messages of the Pi |
| One magnet of the approved type | Sensors |
| The screen with its ribbon, and a pen | Step 8 |
| A cardboard box or foam that carries the screen in the opening | Step 8 |
| One more memory card with the project's own software, and a computer with a card reader | Step 8 |
| Oscilloscope, if you have one | Short events. The steps work without it |

Put the board on blocks at least 25 mm high, so that nothing under it touches the bench. The
side with the square names is up. The front edge has the USB-C socket.

## Test pads

All pads are bare copper on the top side. Their order and nets are in
[`probe_pads.py`](../hardware/pcb/board/probe_pads.py).

| Pad | Printed name | Net | Place |
|---|---|---|---|
| TP8 | `+3V3` | 3.3 V from the Pi | Front edge, first from the left |
| TP9 | `GND` | Ground | Front edge, second |
| TP10 | `+5V` | 5 V behind the input switch | Front edge, third |
| TP11 | `ROCKER ON` | Behind the power switch | Front edge, fourth |
| TP12 | `ROCKER IN` | Before the power switch | Front edge, fifth |
| TP13 | `VBUS` | 5 V from the USB-C socket | Front edge, sixth |
| TP14 | `LED_5V` | Supply of the LEDs | Beside the LED switch U76 |
| TP15, TP16 | `+5V`, `GND` | 5 V behind the input switch, ground | In a row with TP14, towards the front |
| TP17 | `GATE` | Gate of the input switch. Low while the switch is closed | Right of the input switch Q3 |
| TP18 | `+5V` | 5 V behind the input switch | Beside TP17 |
| TP19 | `+3V3` | 3.3 V from the Pi | Beside the console holes |

The console holes `GND`, `TX` and `RX` (J8) are next to TP19. TX is what the Pi sends.

Other nets are read at the Pi socket J1. It opens to the underside, and its solder joints are on
top. Pin 1 has the square pad. The pins are listed in [host](host.md#header-pins). **Pin 1 (3.3 V)
and pin 2 (5 V) are neighbours. Never join them.**

Seen from above, with the front edge towards you:

- **J1**, the socket of the Pi: pin 1 is the right end of the rear row, and pin 2 stands in front of
  it. The odd numbers go to the left in the rear row, the even numbers in the front row.
- **J5**, the pins for the ribbon of the screen: pin 1 is nearest to the squares and pin 14 nearest
  to the front.

Measure both at their joints on top. From below, J1 is mirrored: pin 1 is then at the left end, at
the printed `PIN 1`.

![The joints of J1 and J5 with their numbers, seen from above](images/pins-from-above.svg)

The small resistors and capacitors have no printed name. Zoom into
[`board-top.svg`](../hardware/pcb/generated/board-top.svg) in a browser to read all of them. The
ones on this page, with the front edge towards you:

| Part | Place |
|---|---|
| R21, R20 | Left and right of D1, behind the USB-C socket |
| Q3 | The input switch, behind the USB-C socket and D1 |
| R33 | Left of D1. C141 stands behind it |
| R5, R4, R42, R40, R41 | Left of C141, one in front of the other, from the back to the front |
| U80 | The comparators, left of these five |
| U81, R43 | The reference and the resistor that feeds it, left of U80 |
| D3, R47 | In front of U80, D3 first |
| D2, C160, C161 | In a row that leads to the left from D3 |
| R44 | Behind C161, a little to its left |
| C163 | First from the left in the row behind U80 |
| R46, C162 | Third and fourth part to the right of Q3, after Q4 and R45 |
| R19, R8 | Right of the rocker header J7, the front one and the back one |
| C164 | Right of R19 and R8 |
| R14, R23 | Left of U76, the middle one and the front one of three |
| R22 | Directly in front of U76 |
| F1 | Behind J5, next to its pin 1 |
| Q11, Q10 | Left of J5, in its front half, Q11 behind Q10 |

## Step 1: look

Without power, Pi, screen or power switch.

- [ ] The printed title names the revision that you ordered.
- [ ] C1 and C140 under the board: the plus leg is at the printed plus sign.
- [ ] D1 beside the USB-C socket: the end with the band is at the dot.
- [ ] Every chip and LED: pin 1 is at the dot. Every second row of LEDs is turned by half a turn.
- [ ] The contacts of J6, Q3 and U80 are clean, without bridges. Use a magnifier.
- [ ] R33 and C141 beside D1: both ends are soldered. Use the magnifier, because step 2 does not
      find a bad joint there with every meter.
- [ ] The 14 pins of J5 are straight and lie flat along the board.
- [ ] No pad of the Pi socket is without solder.

## Step 2: resistance, still without power

Red probe on the first point, black on the second. Large capacitors make the reading climb, so
wait until it stands still. Where the table says "above", you can go on as soon as the reading has
passed the limit.

- Where the table gives a single value, a resistance may be 10 % off and a capacitance 25 %.
- **If a resistance is too low, swap the two probes, wait, and read again. The higher of the two
  readings counts.** The voltage of a meter can wake a chip, and that lowers the reading. In the
  row with J5 pins 12 and 10 the red probe stays on J5.
- Swapped probes can hide a part that is turned around. So look at D1, C1 and C140 once more, as in
  step 1.

| From | To | Expected | If it is wrong |
|---|---|---|---|
| TP13 `VBUS` | TP9 `GND` | 2 to 25 kΩ | Lower: a bridge at J6 or Q3, or D1 is turned around, which the diode test below shows. About 1 Ω: C141 is shorted. Do not connect a supply. Higher: R4 or R5 has no solder joint |
| TP10 `+5V` | TP9 `GND` | Climbs, ends above 1 kΩ | Short on the 5 V plane, or C1 is turned around |
| TP14 `LED_5V` | TP16 `GND` | Climbs, ends above 100 Ω | Short at an LED, or C140 is turned around |
| TP8 `+3V3` | TP9 `GND` | Climbs, ends above 100 Ω | Short at a sensor or an expander |
| TP8 `+3V3` | TP10 `+5V` | Above 1 kΩ | **Do not fit a Pi.** 5 V would reach its 3.3 V pins |
| TP13 `VBUS` | TP12 `ROCKER IN` | 220 Ω | R19 is wrong or missing |
| TP11 `ROCKER ON` | TP9 `GND` | About 1 kΩ | R8 is wrong or missing |
| J1 pin 1 | TP8 | Below 1 Ω | The Pi socket is not where it should be. Do not fit a Pi |
| J1 pins 2 and 4 | TP10 | Below 1 Ω | As above |
| J1 pin 6 | TP9 | Below 1 Ω | As above |
| J1 pin 37 | TP9 | About 48 kΩ | The LEDs would not stay off while the Pi boots |
| One end of R33 | Its other end | 0.7 to 1.5 Ω, after you subtract what the probes read when they touch | The input rings higher at the moment a cable is plugged in |
| TP13 `VBUS` | TP9 `GND`, with the meter set to capacitance | Above 7.5 µF | About 5 µF: C141, R33 or C164 has no solder joint. Without the first two the input rings higher |
| One end of R40 | Its other end | 10 kΩ | The input switch could open too late when a supply runs away |
| One end of R46 | Its other end | 24 kΩ | Near 0: a source of 20 V could get past the input switch for a moment |
| One end of R47 | Its other end | 220 Ω | Near 0: the comparators could lose their supply during a short |
| One end of C160 | Its other end, with the meter set to capacitance | About 5 µF | As above. Far too high: swap the probes |
| J8 `RX` | J1 pin 10 | 1 kΩ | Near 0: do not connect a serial adapter while the board is off |
| One end of R22 | Its other end | 43 kΩ | Near 0: a short at the LEDs would not be limited. Do not switch the LEDs on |
| TP10 `+5V` | J5 pin 1 | 0.3 to 3.5 Ω, after you subtract what the probes read when they touch | Near 0: a bridge at the fuse F1. Nothing would limit a ribbon that is plugged wrong |
| J1 pins 24, 13, 22, 33 and 11 | J5 pins 3, 4, 5, 8 and 11, each to its own | 330 Ω each | Near 0: a ribbon that is plugged wrong could overload that pin of the Pi |
| J1 pins 19 and 23 | J5 pins 6 and 7, each to its own | 386 Ω each | As above. Also, the picture may have errors |
| J1 pins 21 and 7 | J5 pins 9 and 13, each to its own | 1 kΩ each | As above |
| J5 pins 12 and 10, with the red probe | J1 pins 16 and 18, each to its own | Above 100 kΩ | A bridge at Q10 or Q11. The 5 V of the touch bus would reach the Pi |
| TP8 `+3V3` | J1 pin 36 | 10 kΩ | Near 0: the Pi would never see a fault at the LEDs. Far above: R23 has no solder joint, and only the weak pull-up inside the Pi holds the line |

The capacitance from TP13 to TP9 finds a missing part only with a meter that uses a low voltage.
With more than about half a volt the meter also counts C160, and then a good reading proves
nothing. Only the look at R33 and C141 in step 1 finds a bad joint there.

Then check D2 and D3 with the diode test of the meter: about 0.6 V from the end without the band
to the end with the band, and nothing the other way round. Without them the input switch may open
too late. "Nothing" means that the meter shows no value, often `OL`, or more than 1 V.

The same test on two more parts, each with 0.4 to 0.8 V one way and nothing the other way:

- From TP9, red probe, to TP13. If it differs, D1 is turned around. **Do not connect a supply.**
- From TP18, red probe, to TP13. Near 0 both ways: Q3 is shorted. **Do not fit a Pi.**

The values follow from the parts on the board. Pin 1 of J5 is marked `VCC 5V` under the board. The
limits of 100 Ω and 1 kΩ are practical ones: below them, look for a short.

Now plug in the power switch with its lead at J7. With the red probe on TP12 and the black one on
TP11 you read below 1 Ω when it is on, and between 3 and 26 kΩ when it is off. Leave it off.

## Step 3: first power, without Pi and screen

1. Push the pin strip into pins 1 to 10 of J1, from below. Connect the 1 kΩ resistor between the
   wires of pin 4 (5 V) and pin 6 (ground). Check that the strip sits right: TP10 to TP9 reads
   between 0.8 and 1.1 kΩ, and TP8 to TP10 again above 1 kΩ.
2. Set the bench supply to **5.10 V with a current limit of 0.3 A**. Switch its output on and
   measure at the USB-C plug **before you plug it in**: 5 V on the right contacts, plus and minus
   not swapped. Switch the output off and plug in.
3. Do the first row of this table. If it fits, **raise the limit to 2 A** and go on:

| Do | TP13 `VBUS` | TP12 | TP11 | TP17 `GATE` | TP10 `+5V` | Current |
|---|---|---|---|---|---|---|
| Supply on, power switch off | 5.10 V | 5.10 V | 0 V | About 5 V | 0 V | Below 2 mA |
| Switch on, wait a second | 5.10 V | 4.2 V | 4.2 V | Near 0 V | 5.10 V | About 10 mA |
| Switch off again | 5.10 V | 5.10 V | 0 V | About 5 V | Falls to 0 V within some seconds | Below 2 mA |

`+5V` comes about half a second after you switch on. While it rises, the current jumps to 0.7 to
1.9 A for some milliseconds, which the meter of the supply may not show. TP8 and TP14 stay at 0 V:
3.3 V comes only from the Pi, and the LEDs are off. Pin 1 of J5 reads the same as TP10.

If the supply stays in its limit, switch off and feel for a warm part. If `+5V` does not come, see
[below](#if-the-input-switch-does-not-work).

With an oscilloscope on TP10, switch on once more. `+5V` takes more than 1.3 ms to rise from 0.5
to 4.5 V, in one go. If it is faster, or stops halfway and comes at a second try, C162 has no
solder joint. Without an oscilloscope, look at the joints of C162 through a magnifier.

### Where the board switches on and off

Leave the 1 kΩ resistor in and the power switch on. Turn the voltage slowly. Read it at TP13 and
watch TP10.

| Turn | `+5V` goes | Calculated |
|---|---|---|
| Down from 5.1 V | Off | 3.73 to 3.96 V |
| Up again | On, about half a second later | 4.18 to 4.44 V |
| Further up, **never above 5.75 V** | Off, by the over-voltage trip | 5.53 to 5.71 V |
| Down again | On, about half a second later | Just below the last value |

The trip may come up to 0.02 V below its range, because the calculation leaves out what the
reference U81 may lose. If the board does not switch off by 5.75 V, stop. The divider R4 and R5,
the comparators or Q4 do not work, and a bad charger would reach the Pi. If `+5V` comes back at
once and not after half a second, D3 has no solder joint. Set 5.10 V again before you go on.

### A short on `+5V`

This shows that the input switch rests between two tries. Without the rest it would get too hot.

1. Switch off. Take the 1 kΩ resistor out, and join the wires of pins 4 and 6. The limit of the
   bench supply is still 2 A.
2. Switch on for two seconds at most, and watch the current and the lamp of the limit. You see
   about three short pulses a second. TP10 stays near 0 V, and nothing gets warm.
3. Many more pulses, or a steady current: switch off at once. The wait does not work. Look at
   C161, C163, R44 and R41.
4. Separate the two wires.

### With a load of 1.9 A

Switch off. Now connect the resistor of 2.7 Ω: one end to the wires of pins 2 and 4, the other to
those of pins 6 and 9. Set the limit to 2.5 A and the voltage to 5.10 V at TP13. The resistor gets
hot: switch on only while you read.

| Between | At most | What it shows |
|---|---|---|
| TP13 and TP18 | 0.06 V | Loss in the input switch |
| TP18 and pin 2 of J1 | 0.05 V | Loss in the copper to the Pi, read at the solder joint of pin 2 on top of the board. The calculation says 7.7 mV with copper of 25 °C and 8.7 mV at 60 °C. Write down a reading above 12 mV: 13 mV or more mean inner copper of half the thickness |

More loss in the input switch lowers the LEDs and the Pi, see [narrow places](#narrow-places).
More loss on the way to J1 lowers the Pi, which then warns earlier.

## Step 4: the real supply

Put the 1 kΩ resistor back in place of the load. Plug in the approved Raspberry Pi supply and
switch on. TP13 and TP10 read the same, between 4.85 and 5.30 V.

- **Above 5.30 V:** do not switch the LEDs on with this supply. Their recommended maximum is
  5.3 V.
- **No voltage at all:** the supply does not see the board. Check R20 and R21 beside the USB-C
  socket.

With an oscilloscope on TP13, plug the cable in with the power switch on. The voltage may rise to
about 6.5 V for a moment. More than 8 V means that R33 or C141 does not work. The simulation had
to guess the cable, so keep the picture.

Switch off, wait until TP10 is at 0 V, unplug, and take the pin strip out.

## Step 5: the Pi

1. Prepare the [bench card](#the-bench-card).
2. Supply off, TP10 at 0 V. Fit the Pi with its four spacers, as in
   [assembly](assembly.md#step-2-circuit-board-and-pi). On the bench the card may be in.
3. Bench supply at 5.10 V, limit 3 A. Switch on.

| Point | Expected |
|---|---|
| TP8 `+3V3` | 3.2 to 3.4 V |
| TP10 `+5V` | Above 4.9 V |
| TP17 `GATE` | Near 0 V: the input switch is closed |
| TP14 `LED_5V` | **0 V during the whole boot** |
| Current | 0.5 to 0.8 A at rest for a 4 Model B. Its maker gives 0.60 A without this board. A 3 Model B takes 0.3 to 0.7 A |

If TP14 rises during the boot, R14 does not hold the LEDs off. Stop and find out why.

With an oscilloscope on TP8, switch on once more. All 64 sensors wake when the 3.3 V appears, and
together they can take 0.17 A for up to a tenth of a millisecond. The voltage has to rise without
falling back. No document says how much the Pi can give here, so keep the picture.

Log in and run `vcgencmd get_throttled`. The answer has to be `throttled=0x0`. Any other value
means that the Pi saw a low voltage or got too hot.

With a Raspberry Pi 5, [host](host.md#raspberry-pi-5) lists what else to look at.

If the Pi does not start, read its messages at the console holes: adapter ground to `GND`, adapter
RX to `TX`, 115200 baud. These two wires are enough to read. **Use a 3.3 V adapter and leave its
supply wire open.** Connect the two wires, and take them off again, only while the supply is off.

## Step 6: sensors

1. `i2cdetect -y 1` shows eight devices, `20` to `27`. A missing one means a bad joint at that
   expander. The [table of the banks](../hardware/shared/hall_banks.py) says which squares it
   reads.
2. Start `python3 squares.py`. Without a magnet it prints `none`.
3. Hold a magnet over some squares, about 7 mm above the board. The printed name on the board and
   the name in the output are the same.

## Step 7: LEDs

`leds.py` lights the first LEDs of the chain until you press Enter. Its numbers are: how many
LEDs, brightness level 1 to 3, red, green, blue.

| Command | You see | Current on top of step 5 |
|---|---|---|
| `python3 leds.py 0 1 0 0 0` | Nothing lights. TP14 rises to the voltage of TP15 | At most 0.07 A |
| `python3 leds.py 1 1 255 0 0` | The LED of H1 is red | |
| `python3 leds.py 1 1 0 255 0` | It is green | |
| `python3 leds.py 1 1 0 0 255` | It is blue | |
| `python3 leds.py 64 1 255 255 255` | All 64 are dim white | At most 0.20 A |
| `python3 leds.py 64 3 255 255 255` | All 64 are white | At most 0.46 A |

- **Any LED lights in the first line:** stop. The LEDs do not wait for data, and the design rests
  on that.
- **Wrong colours:** LEDs that look the same take their colours in another order. Set
  `FIRMWARE_LED_COLOUR_ORDER` in
  [`firmware.env`](../apps/firmware/yocto/meta-firmware/recipes-firmware/firmware/files/firmware.env),
  which explains the numbers. On a written card this file is `/etc/default/firmware` on the partition
  `root`, and only a Linux computer can open it. `leds.py` does not follow this setting, so its
  colours stay wrong.
- **Dark or wrong from one LED onwards:** the fault is at that LED or the one before it. The chain
  runs from H1 to H8, back from G8 to G1, and so on to A1.

While all 64 are white at level 3, measure:

| Between | Limit |
|---|---|
| TP15 and TP14 | At most 0.06 V, the loss in the LED switch |
| Supply and ground of the LED of A8, the farthest corner | At least 4.5 V |

`pinctrl get 16` shows the fault line of the LED switch. It must say `hi`.

With an oscilloscope on TP14, start the first command again. The voltage has to rise in one go and
stand within 25 ms, which is how long the firmware waits before the first real frame. A pause in
the rise means that the switch stops to cool. Note it even if the time fits. The firmware reports
a fault only if the fault line is still low after 50 ms.

## How to plug the ribbon of the screen

**The ribbon has no key.** Both ends also fit the wrong way round and one pin off to either side.
By calculation only one of these mistakes does harm: one pin off, 5 V can meet the ground of the
screen. That can destroy the screen before the fuse F1 gets hot. As long as the board then stays
on, too much current may flow through the screen into the Pi, and no fuse stops it. Nobody has
tried that. The measurement in item 6 below finds a wrong plug before it can do harm.

1. Supply off, TP10 at 0 V. Turn the board over. J5 is the row of 14 pins beside the large
   opening, and every pin has its name printed beside it.
2. Mark one edge of the ribbon at both ends. This wire is number 1.
3. Hold the ribbon so that wire 1 meets the pin marked `VCC 5V`. Push the plug on until it stops.
   **No pin may stay visible beside the plug**, at neither end of the row.
4. Turn the board back. Put the box or the foam under the large opening and lay the screen on it,
   as it sits in the case: glass up, its 14 pins at the end away from J5, with room for the ribbon
   below them. **No joint or pin of the screen may touch the board.** The ribbon runs under the
   screen without a twist.
5. Push the other plug onto the pins of the screen. Wire 1 meets the pin that is marked `VCC`
   there. Again no pin may stay visible.
6. Measure the resistance before you switch on. On the glass side of the screen you see the solder
   joints of its 14 pins. The joint of `GND`, the second one, reads below 1 Ω to TP9. The joint of
   `VCC`, the first one, reads 0.3 to 3.5 Ω to TP10.

**If one of the two readings is higher, do not switch on.** A plug sits wrong, or a wire is
broken.

## Step 8: screen and touch

The bench card has no program for the screen. Use the project's own card for this step.

1. Build it with `just firmware`, or take a finished one. Write
   `dist/firmware/firmware-rpi.img.xz` to another memory card with Raspberry Pi Imager.
2. Supply off. Put the card in, plug the ribbon in as above, switch on.
3. If the screen is still dark a minute later, **switch off at once** and measure the ribbon
   again as above. A wrong plug can harm the Pi as long as the board is on. If both readings are
   right, switch on again.
4. Read the log of the firmware at the console holes, with the adapter connected as in step 5. If
   the screen stays dark or does not react, the log names the part that does not answer. It must
   not say "the screen lost its settings": then the display chip answers otherwise than the
   firmware expects. The maker calls this chip ST7796S or ST7796U.
5. The screen shows a status bar and the main menu. The status bar holds no warning, such as
   "Sensors not working". Touch every row: the row under the finger must react, and no other.
6. Open and close menus for some minutes, and use Settings, Turn Screen. Then watch a still picture
   for a minute. Look for single wrong pixels and shifted lines. The firmware sends the whole
   picture again every 20 s, so an error goes away by itself. One that you see only for a moment
   counts too.

The picture is sent at 9 MHz through a ribbon with a single ground wire. That is simulated, and
nobody has tried it. If the picture has errors, even short ones, lower `WRITE_HERTZ` in
[`st7796.rs`](../apps/firmware/src/hardware/display/st7796.rs) and try again.

With an oscilloscope on J1 pin 16, touch the screen. The line may stay up to 0.55 V above ground
while the touch controller pulls it down. Its maker does not say how strongly it does that.

This image has no login, and no game yet: nothing lights the LEDs. Use the bench card for
everything that needs commands.

When all steps are good, take everything apart again and go on with [assembly](assembly.md).

## If the input switch does not work

Measure at 5.10 V, with the power switch on and nothing connected to `+5V`:

| Point | Expected | If it is wrong |
|---|---|---|
| TP11 `ROCKER ON` | 4.2 V | The power switch, its lead, R19 or R8 |
| One end of R43 | 1.24 V, and at least 4 V at its other end | The reference U81, or the way through R47 and D2 |
| TP17 `GATE` | Near 0 V | About 5 V: something holds the switch open. Look at the comparators U80 and at Q4 |
| TP10 `+5V` | 5.10 V | Q3 has a bad joint, or it is broken |

**A bridge for an emergency.** You can still test the rest of a prototype whose input switch does
not work. With everything off, join pins 1 to 3 of Q3 to its pins 5 to 8 with a short, thick wire.
With the front edge towards you, pins 1 to 3 are the three left ones in the front row, and pins 5
to 8 are the whole back row. Leave out the fourth pin in front: it is the gate.

Then `+5V` is up as soon as there is a supply, and the power switch does nothing. **Use only a
bench supply, at 5.10 V and with a current limit. Never plug in a USB-C supply:** nothing protects
the Pi any more, neither from a high voltage nor from a short. Remove the bridge before the board
goes into its case.

## Narrow places

These points have little room in the calculation. Watch them on the first board.

| What | How little |
|---|---|
| Voltage at the farthest LED, with the weakest allowed supply and the loss of its cable | 4.529 V, only 29.4 mV above the 4.5 V that the LEDs and their buffer need. What the calculation leaves out is in the [assumptions](pcb-assumptions.md#power-on-the-board) |
| Over-voltage trip | A supply at the top of its tolerance reaches 5.517 V with its ripple. The earliest boards switch off at 5.527 V. If a large load goes away all at once, this can happen above 5.2 V already, and the Pi starts again |
| Supply that runs away | 5.97 V on `+5V` until the input switch has opened. The Pi 4B stands 6.0 V |
| Short on `+5V` that stays | By a pessimistic calculation Q3 reaches 106 °C from the strongest 15 W supply and 144 °C from the 27 W supply. It stands 150 °C. Make a short on purpose only with the bench supply and its current limit, as in the step above |
| A supply at the top of its tolerance | Dark LEDs could see about 5.45 V, and 5.51 V with the ripple of the supply. Their recommended maximum is 5.3 V |
| Loss in the copper from the input switch to the Pi | 15.1 mV at 3 A. The voltage table counts with 16.5 mV |
| Magnet of a piece, all tolerances against it | 4.88 mT at its own sensor, which needs 4.8 mT |
| Magnets around an empty square, all 31 other pieces | 0.48 mT at its sensor, which surely lets go below 0.5 mT |
| Picture transfer at 9 MHz | Nothing. The board and the ribbon are made for 9.00 MHz, and that is only simulated: the ribbon has a single ground wire. The screen chip itself is much faster |

## The bench card

A second memory card with Raspberry Pi OS, only for measurements. The project's own image has no
login. Nobody has tried this card on a board; the two programs were only run against simulated
devices.

1. Write Raspberry Pi OS Lite (64-bit) to the card with Raspberry Pi Imager. Set a user, Wi-Fi and
   SSH there.
2. Add the project's boot settings to the end of `config.txt` on the card. This prints them, when
   you run it in this repository:

   ```sh
   sed -n 's/^ *RPI_EXTRA_CONFIG.*= "\(.*\)\\n"$/\1/p' apps/firmware/yocto/kas/firmware.yml | sed 's/\\n/\n/g'
   ```

   Add the line `enable_uart=1` after them. Remove the line `dtparam=audio=on`.
3. Start the Pi, switch on its I²C bus, install the tools, and restart it:

   ```sh
   sudo raspi-config nonint do_i2c 0
   sudo apt update
   sudo apt install iw i2c-tools python3-smbus2 python3-spidev python3-gpiozero stress-ng iperf3
   ```

4. Copy the folder `hardware/shared` from this repository into the home folder of the Pi, and save
   the two programs beside it. They take addresses, pins and square names from there.

`squares.py` prints the squares that hold a magnet. It only reads. **Never write to the
expanders:** a pin that becomes an output works against its sensor.

```python
"""Print the squares that hold a magnet, twice a second. Ctrl+C stops it."""
import time

from smbus2 import SMBus

from shared.dimensions import HALL_BANKS
from shared.wiring import SENSOR_BUS

INPUT_REGISTER = 0x00  # The program only reads: the expander pins must stay inputs.

with SMBus(SENSOR_BUS) as bus:
    while True:
        occupied = []
        for bank in HALL_BANKS:
            levels = bus.read_byte_data(bank.address, INPUT_REGISTER)
            for channel, square in enumerate(bank.members):
                if not levels >> channel & 1:  # Low means that a magnet is near.
                    occupied.append(square.name)
        print(" ".join(sorted(occupied)) or "none", flush=True)
        time.sleep(0.5)
```

`leds.py` lights LEDs in the order that the LED switch needs:

```python
"""Light the first LEDs of the chain: leds.py COUNT LEVEL RED GREEN BLUE"""
import sys
import time

import spidev
from gpiozero import DigitalOutputDevice

from shared.electronics.sk9822 import (
    BLANK_LED_FRAME,
    FRAME_COLOUR_ORDER,
    end_frame_bits,
)
from shared.wiring import HOST_GPIO, HostSignal

CHAIN = 64
count, level, red, green, blue = map(int, sys.argv[1:])
count = min(count, CHAIN)
level = min(level, 3)  # All white then draws up to 0.46 A. The firmware stops at 0.37 A.
colours = {"red": red, "green": green, "blue": blue}
lit = bytes([0xE0 | level, *(colours[name] for name in FRAME_COLOUR_ORDER)])


def frame(lit_leds: int) -> bytes:
    leds = lit * lit_leds + BLANK_LED_FRAME * (CHAIN - lit_leds)
    return bytes(4) + leds + bytes(end_frame_bits(CHAIN) // 8)


spi = spidev.SpiDev()
spi.open(1, 0)
spi.max_speed_hz = 2_000_000
enable = DigitalOutputDevice(HOST_GPIO[HostSignal.LED_EN])
try:
    enable.on()
    for _ in range(50):  # Dark frames while the LED supply rises.
        spi.writebytes2(frame(0))
        time.sleep(0.001)
    spi.writebytes2(frame(count))
    input("Press Enter to switch the LEDs off. ")
finally:
    spi.writebytes2(frame(0))
    enable.off()
```

## The twelve bench checks

The design rests on twelve answers that no calculation can give. The names and questions are in
[`bench.py`](../hardware/pcb/release/bench.py). `just pcb-release proven` asks for one record for
each.

### How to record a check

1. Make the measurement on real parts, and write every value down while you measure.
2. Save the record as `hardware/pcb/board/evidence/<name>.json`. Create the folder with the first
   record.
3. Correct the value in the code if yours differs, and take the point off the list in
   [engineering assumptions](pcb-assumptions.md). A dimension that you have confirmed also leaves
   [`unverified.py`](../hardware/shared/dimensions/unverified.py).
4. Commit it and run `just pcb-release proven`. It lists the records that are missing or
   incomplete, and the dimensions that are still open.

| Field | Content |
|---|---|
| `date` | Day of the measurement, as year-month-day |
| `measured_by` | Who measured |
| `instrument` | What with, so that somebody can repeat it |
| `specimen` | Lot or serial number of what you measured |
| `board_revision` | Only in the second group: the revision printed on the board, such as `A` |
| `readings` | At least one. Each has `quantity`, `value` and `limit`, all as text |
| `passed` | `true` only when every reading is within its limit |

A program never writes a record, and nobody fills one in for you.

**The records below are examples of the form. None of their values was measured.** They say
`EXAMPLE` and `"passed": false`, so a copied example closes no gate.

**Limits marked "proposed"** are not in the design. Agree on them before you measure, so that the
result does not choose its own limit.

**When a check fails**, do not save a passing record. Keep the values, change the design, and
measure again.

## Checks before the boards are ordered

Loose parts are enough for these seven. Do them before you pay for boards. The prototype stage
lists them as a reminder.

### leds-dark

- **Question:** LEDs stay dark at power-up with no data.
- **Why:** 64 LEDs that light by themselves would pull the supply down while the Pi starts.
- **You need:** three loose SK9822 LEDs, a bench supply, a multimeter for current, 10 kΩ
  resistors.

1. Connect one LED: supply and ground with 100 nF between them. Data and clock input each go to
   ground through 10 kΩ, as on the board. Nothing else.
2. Turn the supply from 0 to 5.0 V, slowly at first, then by switching it on. Do this 20 times.
3. Read the current at 5.0 V.
4. Repeat with the other two.

- **Limit:** no light in any of the 20 starts. At most 5 mA for each LED: then 64 of them stay
  below the limit of the LED switch.
- **If it fails:** do not order this LED. Try another lot, or the substitute in
  [`sk9822.py`](../hardware/shared/components/sk9822.py).

```json
{
  "date": "2027-01-31",
  "measured_by": "EXAMPLE, not a measurement",
  "instrument": "EXAMPLE: bench supply and multimeter, maker and model",
  "specimen": "EXAMPLE: SK9822, lot number on the bag",
  "readings": [
    {"quantity": "Starts with light, 3 LEDs, 20 starts each", "value": "0", "limit": "0"},
    {"quantity": "Largest current of one LED at 5.0 V", "value": "1.1 mA", "limit": "at most 5 mA"}
  ],
  "passed": false
}
```

### screen

- **Question:** Screen: the order of its 14 pins, its sizes, which end is the top of the picture,
  and the current at 5 V.
- **Why:** several factories build this module. The opening in the plate and the four posts are
  made for the sizes in the maker's drawing, and a pin in another place can destroy the screen.
- **You need:** the screen, its ribbon, 14 single jumper wires, a multimeter, a bench supply,
  calipers, a loose Pi with its supply, and the project's own card from
  [step 8](#step-8-screen-and-touch).

1. Compare the names printed beside the 14 pins with
   [`display_connector.py`](../hardware/shared/electronics/display_connector.py). Measure from
   `GND` to the ground of the card socket: below 1 Ω.
2. Measure the module and compare every size with
   [`touchscreen.py`](../hardware/shared/components/touchscreen.py): the four holes and their
   places, the glass and its place on the circuit board, and the whole height from the glass to
   the back of the circuit board. Then what the drawings do not settle, at the end with the pins
   on the glass side: how high the solder joints stand, and how high and how far past the edge of
   the glass the thin cables stand. The narrow cable in front is that of the touch panel. The
   wide one and the short strip beside it belong to the display.
3. Check the ribbon with the meter: 14 wires, each to the pin of the same number, and none joined
   to its neighbour. Measure how deep its two housings are, from the opening to the wires.
4. Set the bench supply to 5.00 V with a limit of 0.2 A. Join `VCC` to 5 V and `GND` to ground,
   and leave all others open. The backlight lights. Read the current. `SD_CS` reads 3.1 to 3.5 V,
   the supply that the module makes for itself.
5. Measure from the edge of the glass to the lit picture on all four sides.
6. Take the bench supply off. With the Pi off, connect `VCC` to its pin 2, `GND` to pin 6, and
   `LCD_CS`, `LCD_RST`, `LCD_RS`, `SDI`, `SCK`, `LED` and `SDO` each to the [pin of its
   signal](host.md#header-pins). **Leave the four `CTP` wires off.** The module pulls two of them
   up to 5 V, and here no level shifter protects the Pi. Start the Pi with the project's card:
   the menu waits neither for the sensors nor for the touch panel. The card must be freshly
   written, because it remembers Turn Screen. Note at which end of the module the status bar is,
   and whether you can read it. Single wrong pixels do not count, because the resistors of the
   board are missing here.
7. Look at the main menu from the front in a normally lit room and compare it with
   [its picture](../apps/firmware/tests/display/screenshots/main-menu.png): white letters without
   a tint on dark rows, black between the rows, and no flicker.

- **Limits:** the pins have the order that the board expects. Each size is within 0.2 mm of the
  drawing. The solder joints stand at most 2.6 mm above the circuit board, the cable of the touch
  panel at most 3.0 mm and those of the display at most 2.7 mm. Past the glass the cable of the
  touch panel stands out at most 1.9 mm, those of the display at most 1.0 mm. The housings of the
  ribbon are about 14 mm deep, at most 14.5 mm: a deeper one bends the wires sharply under the
  screen. The current is at most 0.10 A, the value in
  [`supply.py`](../hardware/pcb/board/power/supply.py). The status bar is at the end away from
  the 14 pins, the text is not mirrored, the colours are right and nothing flickers. In the case
  the pins are at White's end, who then reads the menu upright.
- **If it fails:** correct the pin order or the sizes in `hardware/shared` first. The board, the
  case and the plate depend on them.
- **If only the colours or the contrast are wrong, or the picture flickers:** correct
  `GLASS_SETTINGS` in [`st7796.rs`](../apps/firmware/src/hardware/display/st7796.rs).
- **If only the picture is turned or mirrored:** the board and the plate stay as they are. Change
  three places together: the two orientations in
  [`st7796.rs`](../apps/firmware/src/hardware/display/st7796.rs), the one that `Touch::seen_from`
  turns in [`touch/mod.rs`](../apps/firmware/src/hardware/touch/mod.rs), and the direction of the
  picture in [`display_picture.py`](../hardware/cad/components/electronics/display_picture.py).
  With the first two alone, the picture in the drawings would be wrong. With the first one alone,
  every tap would land on another point.

```json
{
  "date": "2027-01-31",
  "measured_by": "EXAMPLE, not a measurement",
  "instrument": "EXAMPLE: multimeter, calipers and bench supply, maker and model",
  "specimen": "EXAMPLE: MSP3526, shop and order number",
  "readings": [
    {"quantity": "Order of the 14 pins", "value": "VCC, GND, LCD_CS to SD_CS", "limit": "the order of J5"},
    {"quantity": "Places of the four holes", "value": "92.0 x 49.6 mm", "limit": "92.0 x 49.5 mm, 0.2 mm more or less"},
    {"quantity": "Glass", "value": "85.0 x 55.4 mm", "limit": "84.96 x 55.5 mm, 0.2 mm more or less"},
    {"quantity": "Height from the glass to the back of the circuit board", "value": "5.8 mm", "limit": "5.9 mm, 0.2 mm more or less"},
    {"quantity": "Solder joints of the pins above the circuit board", "value": "1.3 mm", "limit": "at most 2.6 mm"},
    {"quantity": "Cable of the touch panel above the circuit board, past the glass", "value": "2.8 mm, 1.5 mm", "limit": "at most 3.0 mm, 1.9 mm"},
    {"quantity": "Cables of the display above the circuit board, past the glass", "value": "2.6 mm, 0.7 mm", "limit": "at most 2.7 mm, 1.0 mm"},
    {"quantity": "Depth of the two housings of the ribbon", "value": "14.1 mm", "limit": "at most 14.5 mm"},
    {"quantity": "End of the status bar", "value": "away from the 14 pins", "limit": "away from the 14 pins, not mirrored"},
    {"quantity": "Colours, contrast and flicker", "value": "white without a tint, no flicker", "limit": "the same"},
    {"quantity": "Current at 5.00 V with full backlight", "value": "0.09 A", "limit": "at most 0.10 A"}
  ],
  "passed": false
}
```

### pi-fit

- **Question:** Raspberry Pi: card position and socket heights.
- **Why:** no official drawing gives them for every model. The card has 0.5 mm to spare in the
  case, and the sockets stand under the plate.
- **You need:** one Pi of each model you want to use, a card, calipers.

1. Measure from the Pi's top side to the top of the tallest USB or network socket.
2. Measure from the Pi's underside to its deepest part or solder joint.
3. Put a card in. Measure how far it stands out past the edge, and where it lies along that edge.
4. Measure the plastic strip under the 40 pins.

- **Limits:** the values of your model in
  [`raspberry_pi.py`](../hardware/shared/dimensions/raspberry_pi.py).
- **If it fails:** correct the model there and run
  `PYTHONPATH=hardware python3 -m shared.dimensions`. It names every place that is too narrow.

```json
{
  "date": "2027-01-31",
  "measured_by": "EXAMPLE, not a measurement",
  "instrument": "EXAMPLE: calipers, maker and model",
  "specimen": "EXAMPLE: Raspberry Pi 4 Model B, serial number",
  "readings": [
    {"quantity": "Tallest socket above the Pi's top side", "value": "15.9 mm", "limit": "at most 16.0 mm"},
    {"quantity": "Deepest part under the Pi", "value": "1.8 mm", "limit": "at most 2.0 mm"},
    {"quantity": "Card past the edge", "value": "2.7 mm", "limit": "at most 3.0 mm"},
    {"quantity": "Plastic strip under the pins", "value": "2.5 mm", "limit": "2.54 mm, 0.1 mm more or less"}
  ],
  "passed": false
}
```

### supply-voltage

- **Question:** Supply voltage at the plug with no load and at 1.9 A.
- **Why:** the whole [voltage table](power.md) rests on the supply's brochure, which does not say
  whether the voltage counts before or after the cable.
- **You need:** the approved supply, a USB-C socket on a small board with 5.1 kΩ from each CC
  contact to ground, a multimeter, calipers, the 2.7 Ω resistor.

1. Plug the supply in. Without the CC resistors it gives nothing.
2. Read the voltage at the socket without a load.
3. Connect the resistor and read again at the socket, not at the resistor. Be quick, it gets hot.
4. Measure the plug's own body with calipers. The case has room for one of 12 x 7 mm.
5. Repeat for every type of supply you want to use.

- **Limits:** without load at most 5.3 V, the recommended maximum of the LEDs. At 1.9 A at least
  4.845 V, the second row of the voltage table.
- **If it fails:** too high: use another supply, because the board does not protect its LEDs in
  that range. Too low: read the row of the table that fits, and see whether the LEDs still get
  4.5 V.

```json
{
  "date": "2027-01-31",
  "measured_by": "EXAMPLE, not a measurement",
  "instrument": "EXAMPLE: multimeter, maker and model; 2.7 ohm 25 W resistor",
  "specimen": "EXAMPLE: SC0445, date code on the label",
  "readings": [
    {"quantity": "Voltage at the plug without load", "value": "5.16 V", "limit": "at most 5.3 V"},
    {"quantity": "Voltage at the plug at 1.9 A", "value": "4.98 V", "limit": "at least 4.845 V"}
  ],
  "passed": false
}
```

### sensor-magnet

- **Question:** One sensor with a real magnet and the steel screw beside it.
- **Why:** the field is only calculated, in
  [`piece_field.py`](../hardware/pcb/board/piece_field.py), and without steel. A plate screw stands
  24 mm from the nearest sensor, a board screw with its washer 28 mm. They may bend the field.
- **You need:** a loose DRV5032FA on an adapter, a 100 nF capacitor, a magnet, one plate screw and
  one board screw with its washer, 3.3 V, a multimeter, spacers that are not magnetic.

1. Connect supply, ground and the capacitor. The output needs no resistor. Read it with the meter.
2. Bring the magnet closer from above, flat side down, over the middle of the sensor. Note the
   height of its lower face above the adapter board at which the output goes low. Lift it again and
   note the height at which the output goes high.
3. Turn the magnet over and repeat.
4. Put the plate screw 24 mm beside the sensor and repeat both. Then the same with the board screw
   and its washer at 28 mm.
5. Move the magnet 40 mm to the side, at the height of a piece. This is the next square.

- **Limits:** low at 10 mm or higher, for both poles, with and without the screws. In the finished
  board the magnet is at most 8.6 mm above the circuit board. There it can also be warm, 2.7 mm off
  the middle and between other pieces, which together weaken it as much as the height from 8.6 to
  10 mm (calculated). High again at 26 mm or lower: higher up, even the strongest approved magnet
  is too weak to hold a good sensor. High when the magnet is 40 mm to the side.
- **If it fails:** low only below 10 mm: take a stronger grade of the same size, up to N52. **Never
  take a larger magnet.** It would also hold the sensors of the squares around it, so that a lifted
  piece stays on the board for the program. Still low above 26 mm: the magnet is larger or stronger
  than approved, or the sensor is outside its data sheet.

```json
{
  "date": "2027-01-31",
  "measured_by": "EXAMPLE, not a measurement",
  "instrument": "EXAMPLE: multimeter and calipers, maker and model",
  "specimen": "EXAMPLE: DRV5032FA, magnet S-06-01-N, lot numbers",
  "readings": [
    {"quantity": "Height at which it switches, north down", "value": "12.5 mm", "limit": "at least 10 mm"},
    {"quantity": "Height at which it switches, south down", "value": "12.5 mm", "limit": "at least 10 mm"},
    {"quantity": "Lowest of the two with the plate screw 24 mm beside it", "value": "12 mm", "limit": "at least 10 mm"},
    {"quantity": "Lowest of the two with the board screw 28 mm beside it", "value": "12 mm", "limit": "at least 10 mm"},
    {"quantity": "Greatest height at which it goes high again, of all tries", "value": "16 mm", "limit": "at most 26 mm"},
    {"quantity": "Output with the magnet 40 mm to the side", "value": "high", "limit": "high"}
  ],
  "passed": false
}
```

### printed-samples

- **Question:** Printed samples: one insert, one plate corner with both colours, the switch and
  USB-C wall.
- **Why:** a wrong hole or a rough colour change costs little on a sample and much on the whole
  case.
- **You need:** samples from the same service, material and settings as the later order, one
  insert, one M3 x 8 screw, the power switch, the plugs of the supplies, calipers, a small scale.

1. Measure the insert hole, melt an insert in, and tighten a screw in it by hand.
2. Look at the plate corner from above and hold it against light. Measure its thickness on a light
   and on a dark square.
3. Push the switch into the wall and pull at it. Push every approved plug through its opening
   until it would sit in the socket.
4. Push the lead onto the tabs of the switch. Measure from the front of the wall to the bend of
   the lead. The case has room for 50.5 mm.

- **Limits:** the insert ends level with the surface and holds the screw. The colours meet in a
  clean line at the edge of the squares. The plate is 2.8 to 3.2 mm thick on a light square: on a
  thicker one the sensors miss pieces. Dark squares are 0.4 mm lower. The switch holds, and the plug
  passes without touching. Sizes are in [`case.py`](../hardware/shared/dimensions/case.py)
  and [`tile_plate.py`](../hardware/shared/dimensions/tile_plate.py).
- **If it fails:** change the dimension in `hardware/shared/dimensions`, or ask the service for
  other settings. Print the sample again before the case.

```json
{
  "date": "2027-01-31",
  "measured_by": "EXAMPLE, not a measurement",
  "instrument": "EXAMPLE: calipers, maker and model",
  "specimen": "EXAMPLE: order number of the samples",
  "readings": [
    {"quantity": "Diameter of the insert hole", "value": "3.95 mm", "limit": "3.9 to 4.1 mm"},
    {"quantity": "Insert after tightening an M3 screw", "value": "holds", "limit": "does not turn or lift"},
    {"quantity": "Thickness of the plate on a light square", "value": "3.0 mm", "limit": "2.8 to 3.2 mm"},
    {"quantity": "Step from a light to a dark square", "value": "0.4 mm", "limit": "0.3 to 0.5 mm"},
    {"quantity": "Power switch in its wall", "value": "holds", "limit": "both clips hold"},
    {"quantity": "Plug of the 15 W supply in its opening", "value": "passes", "limit": "does not touch the wall"}
  ],
  "passed": false
}
```

### wifi-copper

- **Question:** Wi-Fi with a copper sheet 11 mm above the Pi, with and without a cut-out at the
  antenna.
- **Why:** the board lies over the Pi like a metal lid. It leaves the copper out above the
  antenna, and nobody has shown that this is enough.
- **You need:** a Pi with the bench card, a copper sheet or a plain copper-clad board of about
  150 x 120 mm, spacers of 11 mm, a second computer on the same network, an access point about 5 m
  away.

1. Lay the Pi down, nothing above it. Read the signal ten times with `iw dev wlan0 link`, and the
   speed with `iperf3` for 30 seconds.
2. Put the full copper sheet 11 mm above the Pi, so that it covers the antenna and lies as the
   board would. Repeat.
3. Cut a square of 17 x 17 mm out at the edge above the antenna, as in `ANTENNA_KEEPOUTS_MM` in
   [`strip.py`](../hardware/shared/dimensions/strip.py). Repeat.
4. Do not move the Pi or the access point between the three.

- **Limits (proposed):** with the cut-out at most 10 dB weaker than without a sheet, and at least
  10 Mbit/s.
- **If it fails:** make the area without copper larger in the design, or plan a Wi-Fi stick or a
  cable.

```json
{
  "date": "2027-01-31",
  "measured_by": "EXAMPLE, not a measurement",
  "instrument": "EXAMPLE: iw and iperf3 on the Pi",
  "specimen": "EXAMPLE: Raspberry Pi 4 Model B, serial number",
  "readings": [
    {"quantity": "Signal without a sheet", "value": "-48 dBm", "limit": "for comparison"},
    {"quantity": "Signal under the full sheet", "value": "-67 dBm", "limit": "for comparison"},
    {"quantity": "Signal under the sheet with the cut-out", "value": "-54 dBm", "limit": "at least -58 dBm"},
    {"quantity": "Speed under the sheet with the cut-out", "value": "28 Mbit/s", "limit": "at least 10 Mbit/s"}
  ],
  "passed": false
}
```

## Checks on the finished prototype

These five need an assembled board of the revision you want to rely on. Each record names that
revision. After a change of the board they start again.

For commands, put the [bench card](#the-bench-card) in through the hatch. The firmware has no game
yet, so the steps imitate the load of one. Repeat `processor-load` and `heat` once there is a
game.

### heat

- **Question:** Heat of the board and the Pi in the closed case.
- **Why:** the case has no fan, and no calculation of the heat exists.
- **You need:** the finished board, a thermometer with two thin wire probes, tape, a room of about
  25 °C.

1. Fix one probe beside the input switch Q3 and one beside the LED switch U76. Lead the wires out
   under the plate and close the case.
2. Light all LEDs, a little brighter than the firmware can: `python3 leds.py 64 3 255 255 255`. In
   a second login load the processor:
   `stress-ng --cpu 4 --timeout 1h`.
3. Every ten minutes read both probes and `vcgencmd measure_temp`. After an hour run
   `vcgencmd get_throttled`.
4. Touch the case above and below the Pi.

- **Limits:** the board at most 60 °C: the voltage calculation assumes copper no warmer than that.
  The Pi below 80 °C and `throttled=0x0`. The case at most 45 °C outside (proposed).
- **If it fails:** lower the processor limit in
  [`firmware.yml`](../apps/firmware/yocto/kas/firmware.yml), or open more vents in the case.
- **With a Pi 5** the processor limit cannot go lower: it is already at the lowest clock that its
  maker supports. Use a larger heat sink of the [allowed height](host.md#raspberry-pi-5), open
  more vents, let fewer cores work, or take another model.

```json
{
  "date": "2027-01-31",
  "measured_by": "EXAMPLE, not a measurement",
  "instrument": "EXAMPLE: thermometer with two type K probes, maker and model",
  "specimen": "EXAMPLE: board 1 of the first batch",
  "board_revision": "A",
  "readings": [
    {"quantity": "Board beside Q3 after 1 h at 25 C", "value": "49 C", "limit": "at most 60 C"},
    {"quantity": "Board beside U76 after 1 h at 25 C", "value": "46 C", "limit": "at most 60 C"},
    {"quantity": "Processor of the Pi after 1 h", "value": "68 C", "limit": "below 80 C"},
    {"quantity": "vcgencmd get_throttled", "value": "0x0", "limit": "0x0"},
    {"quantity": "Outside of the case", "value": "36 C", "limit": "at most 45 C"}
  ],
  "passed": false
}
```

### wifi-range

- **Question:** Wi-Fi range in the closed case.
- **Why:** screws, magnets, the copper of the board and the case all lie around the antenna.
- **You need:** the closed board, an access point, a second computer, a tape measure.

1. Place the board at 1, 5 and 10 m from the access point, the last with a wall between them.
2. At each place read `iw dev wlan0 link` ten times and run `iperf3` for 30 seconds.
3. Turn the board by 90 degrees and repeat at the worst place.

- **Limits (proposed):** at 10 m and through one wall at least -75 dBm and 2 Mbit/s, in every
  direction.
- **If it fails:** compare with your `wifi-copper` values. If those were good, the case or the
  screws are the cause. Else change the area without copper.

```json
{
  "date": "2027-01-31",
  "measured_by": "EXAMPLE, not a measurement",
  "instrument": "EXAMPLE: iw and iperf3 on the Pi",
  "specimen": "EXAMPLE: board 1 of the first batch",
  "board_revision": "A",
  "readings": [
    {"quantity": "Weakest signal at 10 m behind one wall", "value": "-68 dBm", "limit": "at least -75 dBm"},
    {"quantity": "Lowest speed at 10 m behind one wall", "value": "9 Mbit/s", "limit": "at least 2 Mbit/s"}
  ],
  "passed": false
}
```

### processor-load

- **Question:** Processor limits while a game is played.
- **Why:** the image holds the processor clock down, so that a weak supply still feeds the LEDs.
  The values are starting points.
- **You need:** the board with its plate off, the approved supply, a USB-C power meter between
  supply and board, a multimeter.

1. Light all LEDs with `python3 leds.py 64 3 199 199 199`. That is as bright as the firmware lets
   a white board be.
2. Load the processor in a second login: `stress-ng --cpu 4 --timeout 10m`.
3. Read the current at the USB-C meter, and the voltage between TP10 and TP9.
4. Read the voltage at the LED of A8, between its supply and ground.
5. Run `vcgencmd get_throttled`.
6. Repeat with the longest cable and the weakest supply that you want to allow.

- **Limits:** at least 4.63 V at TP10, where the Pi would warn. At least 4.5 V at the LED.
  `throttled=0x0`. At most 1.3 A in total: 0.75 A for the Pi, 0.15 A for screen and sensors,
  0.37 A for the LEDs. The current does not count for a Pi 5, see below.
- **If it fails:** lower `arm_freq` for that model in
  [`firmware.yml`](../apps/firmware/yocto/kas/firmware.yml). If the LEDs fall below 4.5 V before
  the Pi warns, also lower their current limit.
- **With a Pi 5** nobody has published the current at the clock of the boot settings. Its maker
  gives 0.59 A at rest and 1.98 A with every core busy at full clock, so 0.75 A is hardly
  possible. Write its current down, and judge by the two voltages and `throttled=0x0`. The whole
  board has to stay below 3 A, which is what the 15 W supply gives. If it fails, a lower
  `arm_freq` is no way out, because the maker supports none. Use a supply that holds its nominal
  voltage, lower the current limit of the LEDs, let fewer cores work, or take another model.

```json
{
  "date": "2027-01-31",
  "measured_by": "EXAMPLE, not a measurement",
  "instrument": "EXAMPLE: USB-C power meter and multimeter, maker and model",
  "specimen": "EXAMPLE: board 1 of the first batch, Raspberry Pi 4 Model B",
  "board_revision": "A",
  "readings": [
    {"quantity": "Voltage at TP10 under full load", "value": "4.88 V", "limit": "at least 4.63 V"},
    {"quantity": "Voltage at the LED of A8", "value": "4.84 V", "limit": "at least 4.5 V"},
    {"quantity": "Current from the supply", "value": "1.2 A", "limit": "at most 1.3 A"},
    {"quantity": "vcgencmd get_throttled", "value": "0x0", "limit": "0x0"}
  ],
  "passed": false
}
```

### all-squares

- **Question:** All 64 squares with real pieces.
- **Why:** one sensor on the bench says nothing about 64 of them, about pieces side by side, or
  about the last LED of the chain.
- **You need:** the finished board, all 32 pieces with their magnets, one loose magnet, the bench
  card.

1. Run `python3 squares.py`. The empty board prints `none`.
2. Put one piece on every square in turn. Each time exactly that square appears, and it goes away
   when you lift the piece.
3. Set up the start position. The 32 squares appear and no others.
4. Put eight pieces around an empty square, on all sides and corners, **all with the same pole
   down**. Mixed poles would cancel each other and hide the fault. Set a ninth piece on the square
   and lift it by 10 cm, once slowly and once quickly. The square has to become empty each time.
5. Do the same with the loose magnet instead of the ninth piece, first with its pole like the
   others and then **turned over**. Turned over is the harder case: the fields of the neighbours
   and of the magnet then add up all the way. Do steps 4 and 5 on one square in each quarter of the
   board.
6. Leave the start position for ten minutes. The output must not change.
7. Light all LEDs in red, green, blue and white with `leds.py`. All 64 show the same colour.

- **Limits:** no missed square, no wrong square, no flicker, no wrong LED.
- **If it fails:** one square: look at its sensor and magnet. Eight squares of one block: look at
  their expander. A square that stays occupied between eight pieces: check the size of the magnets,
  then exchange its sensor. LEDs from one point onwards: look at the link before it.

```json
{
  "date": "2027-01-31",
  "measured_by": "EXAMPLE, not a measurement",
  "instrument": "EXAMPLE: squares.py and leds.py on the bench card",
  "specimen": "EXAMPLE: board 1 of the first batch, piece set 1",
  "board_revision": "A",
  "readings": [
    {"quantity": "Squares read correctly with one piece", "value": "64", "limit": "64"},
    {"quantity": "Wrong squares in the start position", "value": "0", "limit": "0"},
    {"quantity": "Four squares between eight pieces after lifting the ninth", "value": "empty", "limit": "empty"},
    {"quantity": "The same with a loose magnet turned over", "value": "empty", "limit": "empty"},
    {"quantity": "Changes in ten minutes without a move", "value": "0", "limit": "0"},
    {"quantity": "LEDs with a wrong colour", "value": "0", "limit": "0"}
  ],
  "passed": false
}
```

### printed-fit

- **Question:** Fit of the printed case, plate and hatch.
- **Why:** the 3D checks treat every part as exact and rigid. A print this large shrinks and
  bends.
- **You need:** the first printed set, calipers of 450 mm or a steel rule, a straight edge, feeler
  gauges.

1. Measure length and width of case and plate.
2. Lay both on a flat table and find the largest gap underneath with a feeler gauge.
3. [Assemble](assembly.md) the board. Note every place where a part has to be forced.
4. Measure the gap around the plate, and how far the glass lies below the plate.
5. Take the card out through the hatch and put it back, five times.

- **Limits:** sizes within 0.2 % of the values in
  [`case.py`](../hardware/shared/dimensions/case.py). At most 1 mm out of flat. The glass lies 0.0
  to 0.5 mm below the plate. The card comes out without force: it has 0.5 mm to spare.
- **If it fails:** ask the service for a new print if it broke its promise on size or flatness.
  Else widen the gap in `hardware/shared/dimensions`, and print again.

```json
{
  "date": "2027-01-31",
  "measured_by": "EXAMPLE, not a measurement",
  "instrument": "EXAMPLE: steel rule, feeler gauges and straight edge",
  "specimen": "EXAMPLE: order number of the printed set",
  "board_revision": "A",
  "readings": [
    {"quantity": "Length of the case", "value": "425.6 mm", "limit": "425.2 to 426.8 mm"},
    {"quantity": "Length of the plate", "value": "419.3 mm", "limit": "418.8 to 420.4 mm"},
    {"quantity": "Largest gap under the case", "value": "0.6 mm", "limit": "at most 1 mm"},
    {"quantity": "Glass below the plate", "value": "0.3 mm", "limit": "0.0 to 0.5 mm"},
    {"quantity": "Card out and in again", "value": "5 of 5", "limit": "5 of 5 without force"}
  ],
  "passed": false
}
```
