# Circuit board

Python describes the whole board: its parts, how they are connected, where they stand and
where the copper runs. KiCad files, pictures and order files are generated from it.

**No board has been built.** Every check here works on files. It cannot show that a real
board works or is safe.

## Commands

Run them in the development container, from the root of the repository.

| Command | What it does |
|---|---|
| `just pcb` | Checks the source, then writes `generated/`. The same as `review` below |
| `just pcb-release prototype` | Lists what is open before the first small order |
| `just pcb-release proven` | Lists what is open before anyone relies on the board |

For a shorter loop, use a recipe of this folder with
`just --justfile hardware/pcb/justfile <recipe>`:

| Recipe | What it does |
|---|---|
| `quality` | Lint and types |
| `board-tests` | The circuit of this board: connections, power, LEDs, sensors, copper plan |
| `component-tests`, `component-checks` | Every part: pins, lands, sizes, data sheet |
| `harness-tests`, `release-tests` | The generator and the release command themselves |
| `check` | All of the above |
| `generate` | Writes `generated/` without checking the source first |
| `record-board` | Records the circuit, the parts and their places after a change on purpose |
| `pr-report main` | Describes how the board differs from another revision |
| `datasheets` | Tries every data sheet link |

## Folders

| Folder | What it holds |
|---|---|
| [`board/`](board) | This board |
| [`components/`](components/README.md) | One file per part: product, lands, named pins, simulation model |
| [`harness/`](harness) | The reusable generator: circuits, routing, KiCad, SPICE, [checks](harness/checks/README.md) |
| [`release/`](release) | The gates of `just pcb-release` |
| `generated/` | Output. Never edit it |

Sizes, approved parts, signal names and pins come from
[`hardware/shared`](../shared/README.md). Change them there first.

## The board, file by file

[`board.py`](board/board.py) puts these together:

| Subject | Files in `board/` |
|---|---|
| Names of the nets | `nets.py` |
| Power input, LED supply | `power_entry.py`, `led_rail.py` |
| Squares | `sensing.py`, `led_chain.py` |
| Raspberry Pi, screen | `host.py`, `display.py` |
| Test pads, printed text | `probe_pads.py`, `markings.py` |
| Shape, layers, supply areas | `layout.py`, `stackup.py`, `planes.py` |
| Widths and gaps | `design_rules.py` |
| Tracks | `wiring/`, one file per subject |
| Supplies: calculations and simulations | `power/`, `supply_holes.py` |
| Signal lines: levels, edges, noise | `signals/` |
| Field of the magnets under the pieces | `piece_field.py` |
| Limits of the routed copper, of the order files | `copper_checks.py`, `order_file_checks.py` |
| The order of all steps | `generate.py` |

`Board()` only declares. It needs no KiCad and writes nothing, so tests can read it
quickly:

```python
from pcb.board.board import Board

board = Board()
# By the name of the square.
sensor = board.sensors["A1"]
led = board.leds["H8"]
# By the squares that an expander reads.
expander = board.sensor_banks["H1-G4"]
# The parts of the strip, by their shared name.
strip = board.strip_parts
```

## How the copper is declared

- **Paths** (`CopperPath`) are written out from pin to pin, with every bend.
- **Links** (`DirectLink`) name two pins at the same height and get one straight track. The
  LEDs of one row are joined like this.
- **Supply pins** get a via to their plane from the router. The parts of the power input and
  of the LED supply are left out, because their copper is written out as paths.
- **The order** is in [`wiring/__init__.py`](board/wiring/__init__.py). Copper that comes
  first is an obstacle to what follows.
- **Rule areas** (`RuleArea`) give a named rectangle finer tracks, gaps and vias. The
  router and KiCad read the same rule. It counts only for copper that is wholly inside.

Nothing is routed around an obstacle. A path or a link that comes too close to other copper
stops the routing, and the error names both.

## What a generation checks

It stops at the first failure and keeps the previous output.

| Check | Fails when |
|---|---|
| Circuit tests in `board/tests` | One fails, is skipped or does not run |
| Connections | KiCad's netlist differs from the declared circuit |
| Electrical rules (ERC) | Two pins must not share a net, and no exception in `ERC_ALLOWANCES` names them |
| Rule check (DRC) | A gap, width or hole breaks a rule, or a connection is open |
| Copper checks | A supply loses too much voltage or gets one of its vias too warm, an I²C line rises too slowly, a clock has no ground beside it, or a plane is in pieces |
| Order files | The copper, read back from the Gerber and drill files, does not join exactly the pins that the circuit joins, a part in the lists for the assembler lies beside its pads, the stencil has a wrong opening, the print lacks a dot at pin 1 or a plus sign, or the order note differs from the declared board |
| 3D model | A part has no body |

Electrical rules work because every part declares what its pins do (`PinRole`), and the
circuit names the supplies whose source KiCad cannot see, because they enter through a
connector or a diode (`power_flags`).

The limits of the copper checks are in [`copper_checks.py`](board/copper_checks.py). The
calculated values are written to `generated/generation.log`. To read them:

```sh
grep 'calculated from' hardware/pcb/generated/generation.log
```

## The output

`generated/README.md` explains the output, and `output-hashes.json` lists every file. The most
useful ones:

| File | For |
|---|---|
| `chess-board.kicad_pro` | Opening the board in KiCad |
| `board-top.png`, `board-bottom.png` | Copper, print and names |
| `board-3d-top.png`, `board-3d-bottom.png` | What a soldered board looks like |
| `schematic.pdf` | The circuit |
| `chess-board-fabrication.zip` | PCBWay, to make the board |
| `assembly-bom.csv`, `positions.csv`, `assembly-top.pdf`, `assembly-bottom.pdf`, `assembly.md` | PCBWay, to buy the parts and solder them |
| `drc.json`, `erc.json`, `electrical-checks/` | The results of the checks |
| `chess-board.glb`, `pcb-components.json` | The case, which is built around them |
| `manifest.json` | A summary, with the work that is still open |

How to order is in [fabrication](../../docs/fabrication.md).

**3D bodies.** A part may declare its own body (`model_3d`). Every other part gets a box of
its largest size. `3d-models.json` says how exact each one is.

## What stays open

- The circuit tests use simplified models. They know nothing about the pauses between two
  samples of a sensor or the messages on the I²C bus. The field of the magnets is calculated in
  `piece_field.py`, without steel, and not measured.
- Estimates behind the calculations: [engineering assumptions](../../docs/pcb-assumptions.md).
- Measurements on real parts: [bring-up](../../docs/bring-up.md).
