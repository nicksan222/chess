# Automatic component checks

This folder states the checks that apply to every declared component. Component
authors define products, lands and internal pin mappings in `pcb/components/`;
they do not repeat these checks in each component file.

There are three kinds of tests here. The release command has its own beside its code, in
`pcb/release/`:

| Suite | Location | What it proves |
|---|---|---|
| Harness behavior | Colocated `*_test.py` under `harness/` | Validation, rendering and simulation behave correctly, including deliberately invalid fixtures |
| Component-specific behavior | Colocated `*_test.py` under `components/` | A particular component has the expected pin map, dimensions, fixed value and purchasing identity |
| Automatic declaration checks | `test_*.py` in this folder | Every catalog entry satisfies the common checks below |

## Check inventory

| Check | Entry point | Input |
|---|---|---|
| Catalog completeness and uniqueness | `test_catalog.py` | All PCB definitions against the board parts of the shared catalog; bare copper pads carry no approved name |
| Datasheet coverage and availability | `test_datasheets.py` | Every approved part and every PCB product reference, except bare copper and hardware made to a public standard |
| Native pad coverage, net assignments, copper, mask and paste layers, unplated holes, closed courtyards, copper containment and save/reload preservation | `pcbnew/test_components.py` | Every PCB definition rendered and reopened on both sides at 0°, 90°, 180° and 270° |

`catalog.py` is the board-specific adapter. Reusable checks take explicit inputs:
`datasheets.check_all(references)` checks each unique URL for all its consumers;
`pcbnew.board.validate_board(registry, native_board)` compares a rendered board
with its actual component registry. The native renderer calls the latter before
returning or saving a board. It also checks the place and size of screw holes and
alignment marks, keeps every solder land out of board openings and no-copper areas,
and rejects a printed reference that crosses a pad or has no board under it.
Registry validation also checks declared courtyard overlap,
containment by the board edge and its openings, complete pin assignments and
explicit peer connections. An intentional unused pin must have an explained `NoConnect`.

During generation, `pcbnew.netlist.apply_netlist` compares KiCad’s exported
physical terminal map with the circuit, including repeated pads and intentional
no-connects. A mismatch fails before any PCB edits. It then copies KiCad’s unused
pin net names onto their PCB pads. `pcbnew.reports.check_schematic_parity` checks
the saved project against KiCad’s DRC parity results before previews are exported.

The electrical scenarios of the board are in `board/tests/`. The simulation programs that
they run, and the report of what ran, live in `harness/base/spice/render/`. Their
negative controls ensure missing measurements, exceeded limits and unavailable
fixtures cannot pass silently. `pcbnew.planes.check_planes` stops a generation
whose planes are empty or in more pieces than declared.

The catalog native sweep exercises each footprint in isolation. It checks that
pads receive their declared nets; it cannot prove that traces connect pads on a
complete routed board. Production KiCad DRC remains the gate for unrouted pads
and copper clearances.

Harness negative controls deliberately remove or duplicate footprints, corrupt pad
numbers and nets, connect an intentional no-connect, erase pad copper, move pads
outside the courtyard, break courtyard closure, size, side or edge order, add
paste to a bare test pad, take it from a soldered one or print it twice, move or resize
a peg hole, move a screw hole or an alignment mark, and print over a pad.
`harness/base/pcbnew/render/feature_board_test.py` holds one small board that uses
every board feature; its tests read the file back and run KiCad's own rule check.
Local HTTP fixtures exercise redirect loops, missing redirect targets, invalid
schemes, PDF-to-HTML redirects and error responses without external requests.

The documentation gate requires an HTTP(S) URL for every component, except bare
copper and hardware made to a public standard. It also
checks each unique URL once with redirects, bounded concurrency and timeouts.
All availability or response failures produce warnings, regardless of cause;
they do not fail CI or the commit gate. The standalone audit also exits
successfully when only live checks fail. Missing or malformed URL definitions
still fail. No retries or transport-error classification are needed.
Some sources are manufacturer-authored PDFs hosted by distributors because
the manufacturer's site blocks automated access. Availability does not verify
part identity or document revision; those still require engineering review.

## The order files, read back

`fabrication/` reads the finished Gerber and drill files and both lists for the assembler
without KiCad, as a factory does. `fabrication.comparison.compare` joins their copper through
the plated holes, and compares every net, pad, hole, track, plane, opening and edge with the
declared circuit. In the print it looks for the dot at pin 1 and the plus sign of every part,
and whether the file takes one away again. In `order-note.txt` it looks for the size, the layer
stack and every other line on which the order depends.
The generation, the Order files gate of the release command and
`release/committed_files_test.py` all call it.

- What a board expects beyond its declaration, it writes down by hand. For this board that is
  [`order_file_checks.py`](../../board/order_file_checks.py).
- `fabrication/gerber.py` and `fabrication/excellon.py` stop at every command that they do not
  know. After a change of KiCad's version, a new command ends the generation until somebody
  has looked at it.
- The names, texts and outlines in the print files are not compared.
- A neck inside a filled area is not looked for. KiCad fills no place that is narrower than the
  least width of the plane.

`base/pcbnew/ignored_checks.py` lists the few checks of KiCad that stay switched off, each with
its reason. A project that leaves out another one stops the generation.

## Measurements on the routed board

These read the copper of the finished board file, after routing and filling. They
are calculations and geometry checks, not bench measurements. The board declaration
calls them with its own nets, limits and reasons.

| Check | What it does | Model and limits |
|---|---|---|
| `pcbnew.reports.check_erc` | Fails on every KiCad ERC finding without an `ErcAllowance` that names all of its pins, and on an allowance that matches nothing | Needs `pin_roles` on the parts and `power_flags` on the circuit; without roles KiCad sees unspecified pins and reports every joint between them |
| `pcbnew.planes.check_planes` | Requires each plane to be filled in one piece per drawn shape | Pieces that meet only through another layer count as split |
| `pcbnew.plane_gaps.check_plane_gaps` | Rejects a gap in a plane that is narrower than a given width | Geometry only; a gap that tapers to a point is an inside corner |
| `pcbnew.clock_ground.check_clock_return` | Requires ground beside a clock track, whole within reach, and a ground via at each layer change | Geometry only; no emissions or impedance |
| `pcbnew.clock_ground.check_ground_beside` | Requires ground beside every other signal, whole within reach | Geometry only; does not ask for ground vias |
| `pcbnew.bus_timing.rise_time_ns` | Estimates the 30 % to 70 % rise time of an open-drain bus from routed length, vias and pins | Microstrip and stripline formulas for thin copper; nothing plugged into the board is included |
| `pcbnew.ampacity.RailModel` | Solves the voltage in fills, tracks, pads and hole walls of a rail under its loads | Resistive sheet of square cells, one temperature, evenly spaced layers; no contacts, solder, fuses or switches |
| `pcbnew.hole_currents.hole_currents` | Finds the current in every via and plated pin of a supply, and how much warmer than the board it gets | The sheet of `ampacity`; IPC-2221 formula for inner tracks, 0.018 mm of plating |
| `pcbnew.net_routes.net_routes` | Reads the tracks from pin to pin of a signal net | Refuses planes, loops and gaps |
| `pcbnew.parallel_tracks.parallel_tracks` | Finds where two nets run side by side on one layer | Straight stretches within one degree; tracks on other layers do not count |
| `pcbnew.coupled_tracks.coupled_tracks` | Capacitance and inductance of parallel tracks on an outer face | Thin bare tracks over one plane, no solder mask |
| `pcbnew.coupled_lines.noise` | Simulates the noise that a switching line puts on a quiet one | No losses; resistors and pins at the ends only |

## Commands

Run from the repository root in the development container:

```sh
just --justfile hardware/pcb/justfile harness-tests
just --justfile hardware/pcb/justfile component-tests
just --justfile hardware/pcb/justfile component-checks
just --justfile hardware/pcb/justfile datasheets
just --justfile hardware/pcb/justfile check
```

The first two commands need no external network. `component-checks` includes live
documentation requests. `check` runs the three kinds of tests, those of the release command, the board-specific ones
from `board/tests/`, lint/type checks and the composed board declaration; review, CI and the
commit gate use it too.
The normal gate requires KiCad and ngspice from the devcontainer.
