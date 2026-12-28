# Hardware

| Folder | What it holds |
|---|---|
| [`shared/`](shared/README.md) | Sizes, approved parts, signals and pins: the contracts that the other two read |
| [`pcb/`](pcb/README.md) | The circuit board: circuit, copper, checks and order files |
| [`cad/`](cad/README.md) | The printed case, plate and hatch cover, made with Blender |

There is no separate schematic. The circuit is declared in
[`pcb/board/board.py`](pcb/board/board.py), and KiCad's files are generated from it.

**Nothing has been built or measured yet.** `just pcb-release prototype` and
`just pcb-release proven` list what is still open. They order nothing.

The [hardware design](../docs/hardware.md) explains the board.
