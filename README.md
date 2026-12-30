<div align="center">

<img src="docs/assets/logo.svg" width="128" alt="Chess logo: the smart chessboard seen from above, with a knight's move glowing through its tiles">

# Chess

### A physical chessboard with software in its bones.

**64 magnetic sensors · 64 RGB lights · a touchscreen · one Raspberry Pi**

[![CI](https://github.com/nicksan222/chess/actions/workflows/ci.yml/badge.svg)](https://github.com/nicksan222/chess/actions/workflows/ci.yml)
[![Firmware](https://github.com/nicksan222/chess/actions/workflows/firmware.yml/badge.svg)](https://github.com/nicksan222/chess/actions/workflows/firmware.yml)
[![Rust](https://img.shields.io/badge/Rust-stable-000000?logo=rust)](Cargo.toml)
[![KiCad](https://img.shields.io/badge/KiCad-9-314CB0?logo=kicad&logoColor=white)](hardware/pcb/)
[![Blender](https://img.shields.io/badge/Blender-4.5-E87D0D?logo=blender&logoColor=white)](hardware/cad/)
[![License: MIT](https://img.shields.io/badge/License-MIT-F7C843.svg)](LICENSE)

[**Explore the hardware**](hardware/README.md) · [**Read the architecture**](docs/architecture.md) · [**Build from source**](docs/development.md) · [**Contribute**](.github/CONTRIBUTING.md)

<a href="hardware/cad/generated/board-assembly-finished.png">
  <img src="hardware/cad/generated/board-assembly-finished.png" width="100%" alt="Blender render of the assembled smart chessboard">
</a>

<sub>This picture is rendered from the <a href="hardware/cad/generated/board-assembly.blend">Blender model in this repository</a>.</sub>

</div>

## About

Chess is an open-source chessboard for real pieces. Every square feels whether a piece
stands on it and can light up in any colour. A touchscreen beside the squares shows the
menus. A Raspberry Pi inside runs everything, in one Rust program.

The whole product is in this repository as source code: the circuit board, the printed
case, the firmware and the image of the memory card. Sizes, parts and pins are written down
once. The board and the case are generated from them, and tests check that the firmware
agrees.

> [!IMPORTANT]
> **No board has been built yet, and the board cannot play a game yet.** What is checked is
> checked by calculation, by simulation and by KiCad. See [project status](#project-status)
> before you order anything.

| | |
|---|---|
| **Sense** | 64 Hall sensors, one per square, read through eight I²C expanders |
| **Glow** | 64 RGB LEDs, one per square |
| **Touch** | A 3.5 inch touchscreen, 320 × 480 pixels |
| **Think** | A Raspberry Pi 4 Model B. The 3B, 3B+, 3A+ and Zero 2 W fit as well. The 5 is [prepared on paper](docs/host.md#raspberry-pi-5) |
| **Power** | USB-C, 5 V, with a rocker switch |
| **Build** | One 320 × 400 mm circuit board, and a printed case, plate and hatch cover |

## Look inside

<table>
  <tr>
    <td width="58%">
      <a href="hardware/cad/generated/board-assembly-open.png">
        <img src="hardware/cad/generated/board-assembly-open.png" alt="Blender render of the board taken apart: plate, circuit board and case">
      </a>
    </td>
    <td width="42%">
      <a href="hardware/pcb/generated/board-top.png">
        <img src="hardware/pcb/generated/board-top.png" alt="Top view of the circuit board from KiCad">
      </a>
    </td>
  </tr>
  <tr>
    <td align="center">The plate, the circuit board and the case</td>
    <td align="center">Every square has a sensor and an LED</td>
  </tr>
</table>

More to open: the [Blender assembly](hardware/cad/generated/board-assembly.blend), the
[KiCad board](hardware/pcb/generated/chess-board.kicad_pcb), the
[schematic](hardware/pcb/generated/schematic/chess-board.svg) and the
[parts list](hardware/pcb/generated/bom.csv).

## How it works

```mermaid
flowchart LR
    P["Pieces with a magnet"] --> H["64 Hall sensors"]
    H --> E["8 expanders"]
    E -->|I²C| PI["Raspberry Pi<br>one Rust program"]
    PI -->|SPI| L["64 RGB LEDs"]
    PI <-->|SPI and I²C| T["Touchscreen"]
```

There is no second processor between the board and the program. The
[architecture](docs/architecture.md) explains why, and the
[hardware design](docs/hardware.md) shows what is on the board.

## Repository tour

| Path | What is inside |
|---|---|
| [`apps/firmware`](apps/firmware/README.md) | The program on the Raspberry Pi and the image of its memory card |
| [`crates`](crates/README.md) | Chess rules, menu, storage, logging and small shared parts |
| [`hardware/shared`](hardware/shared/README.md) | Sizes, parts, signals and pins: the source for board and case |
| [`hardware/pcb`](hardware/pcb/README.md) | The circuit board: circuit, copper, checks and order files |
| [`hardware/cad`](hardware/cad/README.md) | The printed parts: models, checks and renders |
| [`docs`](docs/README.md) | Design, power, ordering, assembly, first power-up and development |

## Start hacking

Open the repository in its [development container](.devcontainer/README.md). It has every
tool in the right version.

```bash
just --list       # every command
just precommit    # the checks before a commit
just generate     # write the board, the case and their pictures again
just check        # everything above, with the firmware for the Pi
```

Each app, crate and hardware folder has its own `justfile` for a shorter loop:

```bash
just --justfile crates/chess/justfile check
just --justfile hardware/pcb/justfile review
just --justfile hardware/cad/justfile generate
```

Two commands say what is still open before boards are ordered. They order nothing:

```bash
just pcb-release prototype   # before the first small batch
just pcb-release proven      # before anyone relies on the design
```

[Development](docs/development.md) has the full workflow. Coding assistants start from
[`AGENTS.md`](AGENTS.md); their skills and roles are described [here](.agents/README.md).

## Project status

| | State |
|---|---|
| Circuit board | Routed. KiCad's checks, the copper checks and the circuit simulations run in every generation |
| Printed parts | Modelled and checked against the board. Not printed yet |
| Firmware | Reads the sensors, shows the menu on the touchscreen, can drive the LEDs. Tested without hardware |
| Playing chess | The rules exist as a library. The board does not use them yet |
| Wi-Fi setup, pairing, installing updates | Not written yet. The menu can check whether an update exists |
| Measurements on real parts | None |

What the design rests on without proof is listed in
[engineering assumptions](docs/pcb-assumptions.md). The steps to order, build and measure a
first board are in [fabrication](docs/fabrication.md), [assembly](docs/assembly.md) and
[bring-up](docs/bring-up.md).

## Where help is welcome

- **Firmware:** join the chess rules to the sensors and the LEDs.
- **Electronics:** review the power entry, the sensing and the routing.
- **Mechanics:** review the clearances, the printing and the light through the plate.
- **Documentation:** find what is hard to follow.

Start with [`CONTRIBUTING.md`](.github/CONTRIBUTING.md). Large ideas belong in
[Discussions](https://github.com/nicksan222/chess/discussions), bugs and small features in
the issue forms. First contributions are welcome.

---

<div align="center">

**Build it. Break it. Teach it a new game.**

Released under the [MIT License](LICENSE) · Please follow the
[Code of Conduct](.github/CODE_OF_CONDUCT.md) · Report security issues via
[`SECURITY.md`](.github/SECURITY.md)

</div>
