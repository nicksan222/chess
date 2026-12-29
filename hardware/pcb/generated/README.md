# Generated PCB

Source: `pcb.board.board.Board()`. Regenerate with
`PYTHONPATH=hardware python3 -m pcb.board.generate`. Edit nothing here by hand:
`output-hashes.json` holds the fingerprint of every file.

## Look at the board

- `chess-board.kicad_pro` opens the project in KiCad. The schematics hold their own symbols and
  the footprints come from the parts' land patterns.
- `schematic.pdf` begins with an index of its pages and of the parts on each.
- `board-top.png` and `board-bottom.png` (seen from below) show the copper, the print and
  the names. `board-3d-top.png` and `board-3d-bottom.png` show what a soldered board looks
  like. `board-routing.png` shows the signal tracks, and `board-connections.svg` the
  declared connections as straight dashed lines.
- `chess-board.glb` is the 3D model that the case is built around. `models/` holds the part
  bodies and `3d-models.json` says how exact each one is.

## Order the board

- `chess-board-fabrication.zip` goes to the board maker. Its `order-note.txt` lists the
  settings for the order form.
- `assembly-bom.csv`, `positions.csv`, `assembly-top.pdf` and `assembly-bottom.pdf` go to
  the assembler; `assembly.md` says how to read them. `loose-parts.csv` holds everything
  else that one product needs.
- These files approve nothing. `just pcb-release prototype` lists what is still open.

## What was checked

- KiCad's rule check is in `drc.json` and its electrical check in `erc.json`. Every part declares what its pins do, so KiCad's electrical check covers the whole circuit.
- The exported netlist and the saved board agree with every declared connection.
- The circuit simulations are in `electrical-checks/`. They use simplified models.
- `manifest.json` counts the results and lists the work that is still open.

No measurement on a real board is part of this folder.
