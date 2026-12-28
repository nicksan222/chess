# Architecture

Chess is a physical chessboard with its own computer. It feels where the pieces stand,
lights up its squares and shows a menu on a small touchscreen. This page explains the
parts of the project and where the lines between them run.

**The hardware has not been built, and the board cannot play a game yet.** The rules of
chess and the board's own software exist, but nothing joins them so far.

## One processor

```text
      64 Hall sensors     touchscreen     64 LEDs
             |                 |             |
            I²C           SPI and I²C       SPI
             |                 |             |
             +--------- Raspberry Pi --------+
                       one Rust program
```

A Raspberry Pi reads the sensors, draws the screen and drives the LEDs directly. It plugs
into a socket under the circuit board. Five models fit.

There is no microcontroller. A second processor would need its own tools, its own way of
being programmed and a protocol that both sides have to agree on. Without it, there is one
program to write, test and update.

## The parts of the project

| Part | What it does | What it must not do |
|---|---|---|
| [`crates/chess`](../crates/chess/README.md) | Rules, legal moves, history of a game | Know that a physical board exists |
| [`crates/menu`](../crates/menu/README.md) | Moves through a menu, by touch or by cursor | Know about screens or about this product |
| [`crates/persistence`](../crates/persistence/README.md), [`logger`](../crates/logger/README.md), [`core`](../crates/core/README.md) | Small shared building blocks | Depend on the firmware |
| [`apps/firmware`](../apps/firmware/README.md) | The program on the Pi, and the image of its memory card | Contain chess rules |
| [`hardware/shared`](../hardware/shared/README.md) | Sizes, parts, signals and pins: the contracts | Import KiCad or Blender |
| [`hardware/pcb`](../hardware/pcb/README.md) | The circuit board | Repeat a number that the contracts hold |
| [`hardware/cad`](../hardware/cad/README.md) | The printed case, plate and hatch cover | Repeat a number that the contracts hold |

`cargo deny` enforces the lines between the crates, and `ast-grep` rules those inside the
firmware. [Development](development.md#quality-checks) lists the checks.

## How the parts stay in agreement

```mermaid
flowchart LR
    S["hardware/shared<br>contracts"] --> P["hardware/pcb<br>board and order files"]
    S --> C["hardware/cad<br>printed parts"]
    P -->|3D model of the board| C
    S -.->|compared by tests| F["apps/firmware<br>pins, sensor table, LED limits"]
```

- **Board and case** read the same contracts. A size that changes there changes in both.
- **The case** is built around the 3D model that the board export writes.
- **The release command** is part of `hardware/pcb` and judges the output of both.
- **The firmware** keeps its own list of pins and sensors, because it is written in Rust.
  The bus numbers and the LED limits stand there too. Tests compare them all with the
  contracts and fail when one side moves alone.

Everything in `hardware/pcb/generated` and `hardware/cad/generated` is output. Change the
source and generate again.

## Inside the firmware

One loop handles everything that happens:

1. **Adapters** watch the hardware and report facts: "a magnet arrived on E4", "a finger
   touches here", "the supply is weak".
2. **The loop** passes each fact to the modules and to the menu. They update the state of
   the product.
3. **Outputs** follow the state and draw the screen and the LEDs.

Tests run the same loop and inject the facts, so they need no hardware.

A fact stays a fact. The sensors say that *something* magnetic stands on E4. Which piece it
is, and whether the move is legal, is for the chess rules to decide. Squares have the type
`chess::Square` everywhere; the table that says which sensor belongs to which square is
part of the sensor adapter.

## The physical product

One circuit board carries the sensors, the LEDs and the electronics. Printed parts enclose
it: a case that holds the board, the screen and the Pi, a plate over everything, and a
small cover over the memory card. Power comes in through USB-C. A rocker switches it.

- [Hardware design](hardware.md): the circuit board.
- [Power](power.md): the way from the plug to the LEDs.
- [CAD](cad.md): the printed parts.
- [Host](host.md): the Pi, its pins and its settings.

## What is missing

- Playing: starting a game, following moves, clocks and promotion.
- Setting up Wi-Fi from a phone, and pairing.
- Installing an update from the menu.
- Every measurement on a real board.
