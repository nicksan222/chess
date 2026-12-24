# Final hardware implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the approved final hardware design into code: a touchscreen board, its case, its
firmware and image, each generated and checked by the repository's own tools.

**Architecture:** `hardware/shared` stays the only source of dimensions, parts, pins and square
mapping. The PCB harness first learns the features the board needs; then the shared contracts
change together with their three consumers (PCB, CAD, firmware). Copper on the strip is declared
track by track; the automatic router keeps the squares.

**Tech stack:** Python 3.12, KiCad 9 (`pcbnew`, `kicad-cli`), ngspice, Blender 4.5, Rust 2024
(`embedded-graphics`, `mipidsi`, `embedded-hal` 1.0), Yocto through kas.

**Spec:** [design](../specs/2026-12-24-final-hardware-design.md),
[data sheet](../specs/2026-12-24-final-hardware-data.md) and
[track plan](../specs/2026-12-24-final-hardware-strip-tracks.csv). Every number below comes from
them. If this plan and the data sheet disagree, the data sheet wins.

## Global constraints

- Easily available parts only. A part needs two sources or a named substitute.
- No buttons, and nothing left over from them. The rocker beside the USB-C socket stays.
- Change `hardware/shared` before regenerating. Never edit generated output by hand.
- Never weaken a test, a design rule or a gate to get a pass. A changed expectation needs a
  reason from the spec in the same commit.
- Each new check is shown to fail on a broken input, in a test beside it.
- No release, upload, order, flash or claim of physical proof.
- Board coordinates: origin at the centre of the playing area, X right, Y up, from above.
  `Placement` in the harness uses the PCB centre, so `_placement` adds 40 mm to Y.
- Six copper layers. Eight only if, after one placement revision, one of these fails: 0 rule
  errors and 0 unrouted; `+5V` drop eFuse to Pi at most 50 mV at 2.82 A; I²C rise time at most
  500 ns; no ground gap under the display or LED clock.
- One writer per file. Tasks in the same wave touch disjoint paths.

## Review focus

The failure modes below are implied by the spec and are the most likely to bite. The task that
owns the code pins each with a test.

1. **A bottom-side part drawn or routed as if it were on top**: mirrored pads on the USB-C socket,
   display connector or rocker header make the board useless. Task 3 tests pad position, layer and
   escape direction; Task 7 tests each part's pin 1 position on the finished board.
2. **LEDs on half the board turned the wrong way** after the board is renamed by 90°. Task 5 and
   Task 7 test the physical row, not the rank.
3. **A touch that lands between or outside rows, or two touches at once**: nothing must activate.
   Task 9 tests row edges, the status bar, a drag off the row and a second finger.
4. **An LED frame above the current limit** through rounding or a brightness setting. Task 9 checks
   every brightness with all-white frames against 0.398 A.
5. **A display that never answers at start-up**: the firmware must keep sensing and retry, and must
   not exit in a way that stops the watchdog from being fed. Task 9 tests a failing bus.

## Files

| Area | Create or change | Responsibility |
|---|---|---|
| Harness geometry | `pcb/harness/base/pcbnew/{outline,layout,pad,stackup,markings}.py`, `render/{outline,layout,pad,footprint,board,identity}.py` | openings, partial planes, keep-outs, fiducials, both silkscreens, slots, stackup |
| Harness routing | `pcb/harness/base/pcbnew/{design_rules,escape}.py`, `routing/*`, `base/pin_role.py`, `render/schematic.py`, `checks/pcbnew/*` | bottom-side fan-out, rule areas, clearance of escapes, ERC roles and gate |
| Shared | `shared/{squares,hall_banks,wiring}.py`, `shared/dimensions/*`, `shared/components/*`, `shared/electronics/*`, `shared/sourcing.py` | orientation, strip, parts, pins, sourcing |
| PCB parts | `pcb/components/**` | one file per part, as today |
| Board | `pcb/board/{board,nets,host,power_entry,led_rail,led_chain,sensing,display,layout,stackup,markings}.py`, `pcb/board/wiring/{__init__,power,leds,strip,sensing}.py` | the board, one subject per file |
| CAD | `cad/board/*`, `cad/components/**`, `cad/harness/checks/*` | case, plate, hatch, STL, fit and assembly checks |
| Firmware | `apps/firmware/src/hardware/{display,touch,leds}`, `src/ui`, `src/hardware/pins.rs`, `crates/menu` | drivers, touch menus, recovery |
| Image | `apps/firmware/yocto/**` | one image for five Pi models |
| Release | `pcb/release/*`, `pcb/__main__.py`, `docs/*` | computed gates, documentation |

---

## Wave 1: tools and tidy-up, no change to the product

### Task 1: Make the existing gates pass

**Files:** `Cargo.toml`, `Cargo.lock`, `apps/firmware/yocto/{Cargo.toml,Cargo.lock}`,
`apps/firmware/yocto/meta-firmware/recipes-firmware/firmware/firmware-crates.inc`,
`.github/workflows/*.yml`, `deny.toml`

- [ ] Reproduce: `just --justfile tooling/quality/justfile dependencies` fails on
  `libsqlite3-sys`, `Url::origin()` and the yanked `async-executor`.
- [ ] Update the affected crates in both lockfiles. No `ignore` entry unless no fixed version
  exists; then give the advisory ID, the reason and the affected code path.
- [ ] Regenerate the Yocto crate metadata with `just firmware-update-crates`.
- [ ] Explain each changed source checksum in the commit message; do not only accept it.
- [ ] Replace `setup-oras@v1` with the pinned current release. Check that the firmware job's
  four-hour timeout is enough for a cold cache and that the cache is saved when a build fails.
- [ ] `just dependencies`, `just rust-test` and `actionlint` pass. Commit.

### Task 2: Split the board code, same result

**Files:** `hardware/pcb/board/*.py`, `hardware/pcb/board/wiring/*.py`,
`hardware/pcb/board/tests/{golden_test,nets_test}.py`

**Produces:**

```python
# nets.py
class BoardNet(Net): ...                    # control and rail nets written out, the rest generated
def square_net(square: SquarePosition) -> BoardNet
def led_link(source: SquarePosition, receiver: SquarePosition) -> tuple[BoardNet, BoardNet]
def led_link_source(source: SquarePosition, receiver: SquarePosition) -> BoardNet  # before a turn resistor
# board.py
class Board(Circuit[BoardNet])              # composes the modules below, nothing else
# host.py, power_entry.py, led_rail.py, led_chain.py, sensing.py, display.py
def add_<subject>(board: Board) -> None
# layout.py
def board_layout(board: Board) -> BoardLayout[BoardNet]
# wiring/__init__.py
def routing_plan(board: Board) -> RoutingPlan
```

- [ ] Write `golden_test.py`: a digest over every component's reference, part, placement and pin
  map, and over the layout, equal to the digest of the code before the split.
- [ ] Generate the 64 sense and 126 link members from `dimensions.BOARD_SQUARES.led_chain`.
- [ ] Split. The golden test and `just --justfile hardware/pcb/justfile check` pass. Commit.

### Task 3: Teach the harness the board's geometry

**Files:** the harness geometry row above, with tests beside each module.

**Produces:**

```python
# outline.py
@dataclass(frozen=True, slots=True)
class Cutout: center: Point; width_mm: float; height_mm: float; corner_radius_mm: float
class BoardOutline: width_mm; height_mm; cutouts: tuple[Cutout, ...] = ()
    def contains(self, placement, courtyard, overhang_mm: float = 0.0) -> bool   # also outside every cutout
    def copper_margin(self, point: Point) -> float                               # distance to edge or cutout
# layout.py (every field added has a default, so existing boards do not change)
MountingHole(..., keepout_diameter_mm: float | None = None)   # no top copper inside this circle
Label(..., side: Side = Side.TOP, rotation_degrees: float = 0.0); Line(..., side: Side = Side.TOP)
Plane(..., polygon: tuple[Point, ...] = (), priority: int = 0)
Keepout(name: str, area: tuple[float, float, float, float], layers: tuple[CopperLayer, ...] = ())  # () = all
Fiducial(reference: str, center: Point, side: Side, copper_mm: float = 1.0, mask_mm: float = 2.0)
BoardLayout(..., keepouts=(), fiducials=(), stackup: Stackup | None = None, identity: BoardIdentity | None = None)
# stackup.py
@dataclass(frozen=True) class StackLayer: name: str; kind: StackKind; thickness_mm: float; material: str = ""; epsilon_r: float | None = None
@dataclass(frozen=True) class Stackup: layers: tuple[StackLayer, ...]; finish: str; def thickness_mm(self) -> float
@dataclass(frozen=True) class BoardIdentity: name: str; revision: str; date: str     # the date is declared
# pad.py
Pad(..., slot_mm: tuple[float, float] | None = None, plated: bool = True, paste: bool = True)
# component.py
ComponentDefinition(..., edge_overhang_mm: float = 0.0, markings: PackageMarkings = PackageMarkings())
@dataclass(frozen=True) class PackageMarkings: pin_one: Point | None = None; polarity: Point | None = None; reference_at: Point | None = None; body_outline: bool = False
```

- [ ] Openings become closed line-and-arc loops on `Edge.Cuts`, and block parts, tracks, vias,
  planes and the router's grid (`blocked_cells`).
- [ ] Keep-outs become KiCad rule areas and block the router. Screw keep-outs apply to tracks, vias
  and pours on top only.
- [ ] Fiducials, marks and back silkscreen are drawn, mirrored where needed; reference text is at
  least 1.0 mm high with a 0.15 mm line and never on a pad.
- [ ] The stackup is written to the board file. Generation fails if its layer count or thickness
  disagrees with the layout.
- [ ] Each rule has a failing case: a part over an opening, a track within 0.5 mm of one, a via in a
  keep-out, a plane outside the board, a stackup 0.2 mm too thick.

### Task 4: Teach the harness routing and electrical checks

**Files:** the harness routing row above, with tests beside each module.

**Produces:**

```python
# design_rules.py
@dataclass(frozen=True)
class RuleArea: name: str; area: tuple[float, float, float, float]; track_width_mm: float; clearance_mm: float; via_diameter_mm: float; via_drill_mm: float
DesignRules(..., areas: tuple[RuleArea, ...] = ())        # written to .kicad_dru as named rules
# base/pin_role.py
class PinRole(StrEnum): POWER_INPUT, POWER_OUTPUT, INPUT, OUTPUT, BIDIRECTIONAL, OPEN_DRAIN, TRI_STATE, PASSIVE, UNCONNECTED
ComponentDefinition(..., pin_roles: Mapping[Pin, PinRole] = {})
Circuit.power_flags: tuple[Net, ...]                        # rails fed through a connector or passive
# checks/pcbnew/reports.py
def check_erc(report: Path, allowed: tuple[ErcAllowance, ...] = ()) -> None     # each allowance has a reason
# checks/pcbnew/clock_ground.py
def check_clock_return(board, clocks: tuple[Net, ...], ground: Net, reach_mm: float = 2.0) -> None
# checks/pcbnew/ampacity.py
def rail_drop_mv(board, net: Net, source: Endpoint, loads: Mapping[Endpoint, float], copper: Mapping[CopperLayer, float]) -> float
# checks/pcbnew/bus_timing.py
def rise_time_ns(board, net: Net, pull_up_ohm: float, pin_capacitance_pf: float) -> float
```

- [ ] `fanout_power`, `signal_escape` and package paths use the pad's own face. A bottom SMD part
  gets its stubs on `B.Cu`.
- [ ] Escape stubs and vias are checked against other copper before they are placed. A conflict is an
  error that names both items, not a silent short.
- [ ] The router's obstacle test uses the rule area of the cell it is in.
- [ ] `check_routed_copper` accepts several planes per net and separate islands only where declared.
- [ ] The routing picture takes its layers from the layout, not a fixed list.

---

## Wave 2: contracts, parts and firmware

### Task 5: Shared contracts

**Files:** `hardware/shared/**`

**Produces:**

```python
# hall_banks.py: a bank is a physical 4 x 2 block; squares follow from the turned board
def square_at(column: int, row: int) -> SquarePosition     # column 0 = lowest X, row 0 = lowest Y
class HallBank: index; first_column; first_row; members; label ("H1-G4"); address; straps
# squares.py: BoardSquare gains physical_column and physical_row; led_chain_index and sensor_number use them
# wiring.py: net names and GPIO numbers of the header table; ASSIGNED_GPIO; TOUCH_BUS = 7
# dimensions/panel.py -> dimensions/strip.py: screen, openings, cable, STRIP_PLACEMENTS
# dimensions/case.py: case, bosses, hatch, vents, feet, Pi variants
# components/: one file per part; ComponentSpec gains sourcing: Sourcing
@dataclass(frozen=True) class Source: distributor: str; order_code: str; stock: int
@dataclass(frozen=True) class Sourcing: checked: date; lifecycle: Lifecycle; sources: tuple[Source, ...]; substitutes: tuple[str, ...]
```

- [ ] Tests first: the eight expander rows of data sheet section 6 word for word; chain `H1..H8,
  G8..G1, F1..F8 .. A1`; corners A1→H1, H1→H8, H8→A8, A8→A1; A1 dark.
- [ ] Every rectangle and check of the collision model becomes `shared/dimensions/layout_model.py`
  with `violations(pi: PiModel) -> tuple[str, ...]`, run for five Pi models, and one test per
  deliberate fault that must be caught.
- [ ] Header pins as in data sheet section 2. A pin test reads `apps/firmware/src/hardware/pins.rs`
  and fails when either side moves alone.
- [ ] Delete buttons, OLED, jack, fuse, harness and rear panel. `UNVERIFIED_DIMENSIONS` keeps only
  what a bench check still has to answer.

### Task 6: Parts

**Files:** `hardware/pcb/components/**`

**Consumes:** Task 3 `Pad`, `PackageMarkings`; Task 4 `PinRole`; Task 5 `ComponentSpec`.

- [ ] Add: `connectors/usb_c_receptacle_16_pin.py` (TYPE-C-31-M-12, slots and pegs, 0.3 mm
  overhang), `connectors/display_connector_18_pin.py` (0.5 mm, contacts named by net),
  `connectors/rocker_header_2_pin.py` (JST XH), `connectors/uart_pads_3_pin.py`,
  `connectors/copper_test_pad.py` (no paste, not bought), `power/led_current_switch.py` (TPS2553DBV),
  `tvs_diodes/unidirectional_tvs_20_volt.py` (SMBJ20A),
  `capacitors/polarized_capacitor_470_microfarad.py`, `capacitors/capacitor_4_7_microfarad.py`, and
  the resistors 33 Ω, 220 Ω, 1.3 k, 5.1 k, 13 k, 24 k, 43 k, 47 k.
- [ ] Change: `gpio_expander_8_bit.py` to TSSOP-16 with its own clearance (0.16 mm gap, 0.20 mm
  track), `hall_sensor.py` to DRV5032FADBZR, `electronic_fuse.py` to TPS259470ARPWR with pin 3 open
  and pin 4 on its pull-up only, `host_gpio_socket_40_pin.py` to C2977589.
- [ ] Every land pattern test quotes its drawing's dimensions; every active part declares pin roles.
- [ ] Remove the parts the design drops. The catalogue test covers exactly the parts in use.

### Task 7: The board

**Files:** `hardware/pcb/board/**`

**Consumes:** Tasks 2 to 6.

- [ ] Circuit first, no copper: the pin map, power chain, display, touch and LED rail of data sheet
  sections 2 and 3. Tests: every header pin's net; USB CC resistors; the over-voltage node touches
  only its divider, capacitor and pin 2; unused buffer inputs tied; LED rotation by physical row;
  pin 1 of each underside part at its expected board position.
- [ ] Electrical tests: `efuse_window_test`, `power_corners_test`, `rocker_threshold_test`,
  `usb_inrush_test`, `led_rail_test`, `led_startup_test`, `clock_edges_test`. Expected values are the
  tables of data sheet section 3, to the stated digits. Keep the five sensing cases; delete the
  eighteen button cases.
- [ ] `wiring/strip.py` declares the 23 strip nets from the track plan as `CopperPath` values with
  named lanes. A test compares them with the committed CSV.
- [ ] Declare the rest: last links to the LED switch, buffer, pull and backlight parts; sensor bus
  above y −160; one ground via within 2 mm of each layer change on both clocks; power copper; plane
  split at y −145.
- [ ] Route until KiCad reports 0 rule errors and 0 unrouted. Check the six-layer conditions and
  write the measured values into the data sheet.
- [ ] Markings: board name, revision, date, square names, pin 1, polarity, connector legends, test pad
  names, three alignment marks per side.
- [ ] Freshness test: committed output matches the source digest. Golden test on netlist, BOM,
  placement and drill summary.

### Task 8: Case and plate

**Files:** `hardware/cad/**`

**Consumes:** Task 5; for the final run the export of Task 7.

- [ ] Case, plate and hatch cover as in data sheet section 5: strip openings, insert holes, screen
  posts, rocker and USB-C wall, card pocket and hatch, vents, feet recess marks, finger notches,
  colour change at z 29.6.
- [ ] Off-board parts for the picture and the fit checks: Pi 3B, screen, cable, rocker, USB plug,
  spacers, screws, washers, feet.
- [ ] `export.py` writes one STL per printed part in millimetres. Tests: closed, one shell, volume
  above zero, size within 0.05 mm of the contract, thinnest skin 1.6 mm.
- [ ] `assembly_test.py` moves each part along its path in the data sheet's assembly order and fails
  on contact: PCB into the case, card in last, screen, plate.
- [ ] Renders: finished, opened, from below, and each printed part.

### Task 9: Firmware

**Files:** `apps/firmware/src/**`, `apps/firmware/tests/**`, `apps/firmware/Cargo.toml`, `crates/menu/**`

**Consumes:** pins of data sheet section 2; bank table of section 6.

**Produces:**

```rust
// crates/menu
impl MenuState { pub fn activate_index(&mut self, index: usize) -> Event<'_, A> }   // Ignored when out of range or blocked
// hardware/display: DrawTarget<Color = Rgb565>, 320 x 480, Orientation::{FacingWhite, FacingBlack}
pub fn initialize(&mut self) -> Result<(), DisplayError>
pub fn is_healthy(&mut self) -> Result<bool, DisplayError>    // reads the panel's status back over MISO
// hardware/touch
pub trait TouchReader { fn read(&mut self) -> Result<Option<Touch>, TouchError>; }
// hardware/leds
pub const MAX_FRAME_CURRENT_MA: u32 = 398;
pub fn frame_current_ma(frame: &LedFrame, brightness: Brightness) -> u32
pub fn encode(frame: &LedFrame, brightness: Brightness, order: ColourOrder) -> Vec<u8>   // scales down, never above the cap
// ui
pub enum UiEvent { Tapped(usize), Back }
```

- [ ] Remove `buttons.rs`, `button_panel.rs`, the button settings and their tests. New pins with a
  parity test against `hardware/shared`.
- [ ] Screen: status bar plus six rows, only changed rows redrawn. Screenshot tests with the
  simulator, as today.
- [ ] Touch: release inside the row that was pressed activates it; a drag off it, a second finger, the
  gap or the status bar do not.
- [ ] LEDs: chain order from the shared bank and square table; cap at 0.398 A, 0.175 A when the Pi
  reports low voltage; FAULT ignored for 20 ms after enable; dark on exit.
- [ ] Menu items under Settings: *Brightness*, *Turn screen*, *Shut down*.
- [ ] Recovery: failing display or touch is reset and retried without stopping the sensors; systemd
  watchdog is fed only while the event loop runs.
- [ ] Hall bank table and the three test files of data sheet section 6. Expander pins stay inputs.

### Task 10: Image

**Files:** `apps/firmware/yocto/**`

- [ ] Data sheet section 7: machine, layer commit, kernel modules, overlays, boot lines, Wi-Fi
  firmware, hardware watchdog, service settings, power-cut-safe root (read-only) with a journaled
  data area.
- [ ] A manifest test lists every required package, module and overlay by name.
- [ ] `just firmware-check` passes. State plainly whether a full image was built.

---

## Wave 3: release, documents, proof

### Task 11: Release command and sourcing rule

**Files:** `hardware/pcb/release/*.py`, `hardware/pcb/__main__.py`, `render/report.py`, `justfile`s

**Produces:** `python3 -m pcb release --stage prototype|proven`; `gates(stage) -> tuple[Gate, ...]`
with `Gate(name, met, detail)`. Prints every unmet gate, exits 1 while one is open, writes a local
record tied to the source digest, never uploads or orders.

- [ ] Sourcing gate: active, two sources or a named substitute, stock for ten boards, checked within 30
  days. Each condition has a failing test.
- [ ] A test proves that no code path writes a bench record.

### Task 12: Documents

**Files:** `README.md`, `docs/*.md`, package READMEs, `.agents/roles/*.md`, `.agents/skills/menu/SKILL.md`

- [ ] Replace the button, OLED, jack and Zero-only text. Correct the LED colour order, the I²C table
  and the reset lines in `docs/host.md`.
- [ ] `docs/bring-up.md`: the bench list as written steps with instruments, limits and a place to
  record each value. `docs/assembly.md`: the assembly order. `docs/fabrication.md`: the order settings.
- [ ] A link and path check over the documents finds no missing file.

### Task 13: Generate, verify, review

- [ ] `just check`, then `just precommit`, in the development container on a clean tree.
- [ ] Look at every picture: board top, bottom and 3D, schematic pages, case, plate, hatch, assembly.
- [ ] Independent review of the whole branch; fix what it confirms; run the checks again.
- [ ] Commit generated output, push, and show the artifacts with what passed, what failed and what only
  a bench test can prove.
