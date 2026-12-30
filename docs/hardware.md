# Hardware design

One circuit board holds everything: 64 squares with a sensor and an LED each, and a
control strip beside them with the power input, a touchscreen and a Raspberry Pi. The Pi
hangs under the strip in a socket. There is no other processor.

**No board has been built.** What this page calls checked is checked by KiCad, by
calculation or by simulation.

![The strip with its cover off, and a cut through it](superpowers/specs/2026-12-24-final-hardware-strip.svg)

## Where each fact lives

| Fact | Home |
|---|---|
| Sizes, places and heights | [`hardware/shared/dimensions`](../hardware/shared/dimensions) |
| Signal names, header pins | [`wiring.py`](../hardware/shared/wiring.py) |
| Where each square lies, and the order of the LEDs | [`squares.py`](../hardware/shared/squares.py) |
| Which expander reads which square | [`hall_banks.py`](../hardware/shared/hall_banks.py) |
| Every approved part, its sources and its substitutes | [`hardware/shared/components`](../hardware/shared/components) |
| The circuit | [`hardware/pcb/board`](../hardware/pcb/board), composed in [`board.py`](../hardware/pcb/board/board.py) |
| The limits and voltages of the supply | [Power](power.md#the-numbers) |

There is no separate schematic. KiCad's schematic, parts list and order files are
generated from the circuit, so they cannot disagree with it.

## Shape and directions

- The squares are 40 mm wide. The origin of all coordinates is the centre of the squares.
- White sits at the left, Black at the right, seen from above with the strip at the front.
  The strip is on White's right, next to the h-file.
- The USB-C socket and the power rocker are at the front edge, where nobody sits.
- The board has two openings: one for the screen, one for the tall sockets of a full-size
  Pi.

## The squares

Each square holds:

- **A Hall sensor** (DRV5032FA) in its centre. It pulls its output low while either pole of
  a magnet is near.
- **An LED** (SK9822) towards one corner.
- A small capacitor beside each of them.

Eight sensors share one **expander** (TCA9554), a chip that the Pi reads over I²C. Each
expander serves a block of four by two squares and stands inside that block, which keeps
the sensor tracks short. How the firmware reads them is in
[host](host.md#reading-the-board).

The LEDs form **one chain**, back and forth over the files from H1 to A1. Each LED passes
data and clock on to the next. LED data and clock leave the Pi at 3.3 V; a buffer on the
strip raises them to 5 V.

## The strip

| Part | What it does | More |
|---|---|---|
| USB-C socket, input switch, rocker header | Power input and its protection | [Power](power.md) |
| LED switch and LED buffer | Supply and signals of the LED chain | [Power](power.md#led-rail-switch) |
| Screen connector | One ribbon for picture, touch and backlight | [Host](host.md#screen-and-touch) |
| Pi socket | 40 pins, from below | [Host](host.md#header-pins) |
| Console pads | Serial console of the Pi, 3.3 V | [Host](host.md#serial-console) |
| Test pads | Bare copper to measure supplies and switching nodes | [`probe_pads.py`](../hardware/pcb/board/probe_pads.py) |

Connectors, the Pi socket and the two large capacitors are on the underside. Everything
else is on top, so the plate can lie close to the squares.

A row of test pads near the front edge has the supplies side by side. Ground lies between
3.3 V and 5 V there, because a probe that joins those two destroys the Pi.

## Layers

| Layer | Carries |
|---|---|
| Top | Signals, supply areas of the strip |
| Inner 1 | Ground |
| Inner 2 | `+5V` under the strip, `LED_5V` under the squares |
| Inner 3 | `+3V3` |
| Inner 4 | Ground |
| Bottom | Signals |

Both signal layers have ground right beside them, so a fast signal always has its return
path next to it. The materials and thicknesses are in
[`stackup.py`](../hardware/pcb/board/stackup.py).

Six layers are enough because the routed board meets four conditions. Every generation checks
them:

- KiCad finds no rule error and no open connection.
- `+5V` loses at most 50 mV between the input switch and the Pi at the largest current.
- The sensor bus rises within 500 ns.
- The ground under the screen clock and the LED clock has no gap.

A board that cannot meet them needs eight layers.

The finest tracks are the clock and the data of the screen, then the sensor bus below the
squares. The widths and gaps are in
[`design_rules.py`](../hardware/pcb/board/design_rules.py).

## Fast lines

| Line | Clock | How it is kept clean |
|---|---|---|
| Screen | 9 MHz | 56 Ω in series at the Pi, a track of 0.127 mm with ground beside all of it, and 330 Ω where the ribbon begins. They slow the edges down, because the 14 wires of the ribbon share a single ground wire |
| LEDs, Pi to buffer | 2 MHz; up to the first LED, 8 MHz would do | 33 Ω in series at the Pi, 1 kΩ in front of the buffer |
| LEDs, buffer to first LED | As above | 56 Ω in series at the buffer |
| LEDs, at three turns of the chain | 2 MHz; the chain cannot run at 8 MHz | 56 Ω in the data line, which takes a longer way there |

Simulations check the clock, data and select lines from the driver to the far end, every link
between two LEDs, and the noise that lines put on their neighbours. Some of the inputs are
estimates. The files in [`signals`](../hardware/pcb/board/signals) list them.

The two I²C buses are slow. The sensor bus uses the pull-ups of the Pi, and the touch bus
has its own on the board. The screen pulls its side of the touch bus up to 5 V, so a transistor in
each line keeps the two sides apart. The rise times are calculated from the routed copper, and the
falling edges are simulated on it.

The ribbon has no key. [`wrong_plug.py`](../hardware/pcb/board/signals/wrong_plug.py) calculates
what flows if somebody plugs it one pin off or the wrong way round. Two of the three mistakes harm
nothing. The third can destroy the screen, and the Pi too if the board stays on.

## What is checked

| Check | When | What it covers |
|---|---|---|
| Collisions and fits | On every import of the shared dimensions | Parts, openings, case and all six Pi models |
| KiCad rule check | Every generation | Gaps, widths, holes, open connections |
| KiCad electrical check | Every generation | Pins that must not share a net |
| Copper checks | Every generation | Voltage loss, warm vias, I²C rise time, ground beside the clocks, whole planes |
| Circuit tests | `check` and every generation | Sensors and magnets, supplies and their faults, ratings of the parts, the level of every signal in every power state, edges and noise |
| Order files | Every generation | The copper in the Gerber and drill files joins the same pins as the circuit, and the print shows every dot at pin 1 and every plus sign |
| Firmware agreement | Shared tests | Pin and expander tables of the firmware, boot settings of the image, bus speeds |

Run them with:

```sh
just --justfile hardware/shared/justfile check
just --justfile hardware/pcb/justfile review
```

The [PCB README](../hardware/pcb/README.md) explains the output.

## Before an order

`just pcb-release prototype` and `just pcb-release proven` list what is still open. They
order nothing. The estimates behind the design are in
[engineering assumptions](pcb-assumptions.md), and the measurements that settle them in
[bring-up](bring-up.md).
