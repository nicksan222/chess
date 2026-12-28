# Firmware

The program that runs on the Raspberry Pi, and the image of its memory card.

It reads the 64 sensors and the touchscreen, shows the menu, dims the lights when the
supply is weak and can light the LEDs. **It cannot play chess yet**, and nothing lights an
LED so far. It has only run in tests, without the board.

How it meets the hardware (pins, buses, boot settings, what happens when a device fails) is
in [Host](../../docs/host.md). This page is about the code.

## Commands

| Command | What it does | Needs |
|---|---|---|
| `just --justfile apps/firmware/justfile check` | Lints and tests | Nothing else |
| `just firmware-binary` | Links the whole program for the Pi | The development container |
| `just --justfile apps/firmware/justfile yocto-check` | Checks that the program compiles with the crate versions of the image | Nothing else |
| `just firmware-check` | Reads the image recipes and plans the build | Docker |
| `just firmware` | Builds the image into `dist/firmware` | Docker, hours |

The [image README](yocto/README.md) explains the recipes and their cache.

## How it works

```text
 sensors   touch   supply                                screen   LEDs
    |        |        |                                     ^       ^
    +--------+--------+                                     |       |
             | HardwareEvent                                +---+---+
             v                                                  |
   +---------------------- one loop ----------------------+     |
   |  every module sees the event, then the menu does     |-----+
   +------------------------------------------------------+  Snapshot
             ^                                  |
             | ModuleEvent (a result)           | Request (a tap in the menu)
             +------------- modules <-----------+
```

- **One loop** (`src/runtime/`) owns the state. The program and the tests run the same one.
- **Adapters** (`src/hardware/`) report facts, such as "a piece arrived on E4". They know
  nothing about menus or chess.
- **Modules** (`src/modules/`) hold what the product does. Slow work runs beside the loop
  and reports back.
- **Outputs** (`src/outputs.rs`) follow the latest `Snapshot` and draw the screen and the
  LEDs. A missing screen or LED chain never stops the program.

At the start, `src/main.rs` reads the settings, starts the loop, opens the devices and then
tells systemd that it is ready. When it ends, it turns the screen and the LEDs dark.

| Folder in `src/` | What it holds |
|---|---|
| `hardware/` | Drivers and Linux adapters. `pins.rs` is the only place with pin numbers |
| `board.rs`, `devices.rs` | Names of the Linux devices, and how to open them |
| `events/` | The channels that carry events |
| `runtime/` | The loop and the state |
| `modules/` | What the product does |
| `menu/` | The menu of the product, and what the screen says about it |
| `ui/` | Drawing, layout and taps. Knows nothing about this product |
| `system/` | systemd: ready, heartbeat, stop |
| `tuning/` | Values to adjust without building again |
| `harness.rs` | The way tests drive the program |

## Modules

Each folder in `src/modules/` is one module. `src/modules/mod.rs` lists them once, in the
order in which they start:

| Module | What it does |
|---|---|
| `connection` | Wi-Fi through NetworkManager: status, scan, own hotspot, join a network. Its menu entries do nothing yet |
| `firmware` | Asks GitHub for the latest release and compares it with the installed version. It cannot install one yet |
| `play`, `pairing` | Menu entries that do nothing yet |
| `pieces` | Which squares hold a piece, and what changed last |
| `device` | Brightness, the side the screen faces, shutting down. It remembers the settings |

### The rules

- A module shows the outside only its **facade** and the types that go with it: `Settings`,
  `Status`, `Request` and `MENU`. Its other files are private.
- A module asks for another one's facade with `context.get::<Connection>()`. It can only
  use modules that stand above it in the list, so there are no circles. A wrong order fails
  at the start and in every test.
- Every hardware event goes to every module, in the order of the list, and then to the menu.
- A request from the menu goes to the module that owns it.
- A call into another module must not hang. Give it a time limit.

### Adding a module

1. Create `src/modules/<name>/mod.rs` with a facade type, `Settings`, `Status`, `Request`
   and an `Engine` that implements `Module`. The contract is at the top of
   `src/modules/module.rs`. Use `Never` as the `Request` of a module without menu entries.
2. Add one line `<name>: <Facade>,` in `src/modules/mod.rs`, below every module it uses.
3. If it has menu entries, define `MENU`, return it from `Module::MENU` and list it in
   `src/menu/definition.rs`. A test fails if you forget.

For a menu whose entries do nothing yet, `Request`, `MENU` and
`super::registry::placeholder!` are enough. `play` is an example.

### Work that takes time

- A **plain** entry leaves the menu free while the work reports `progress` and `finish`.
- A **blocking** entry holds the menu until its request reports `finish`. It may offer a
  second request that cancels the work; the screen shows it as a row to tap. "Check for
  Updates" works like this.
- Work without a menu entry may start in `new`. It ends when the module is dropped.

### The update check

It looks for the simplest cause first, so that a failure has a useful name: Wi-Fi not
connected, clock not set, no internet, host not reachable, service down, too many requests.
Each step has a time limit. The release is read from GitHub over HTTPS, and its `v<version>`
tag is compared with the version of this program.

## The menu and the screen

- `src/menu/definition.rs` decides which menus the product shows, and in which order.
- `src/menu/view.rs` turns the state into a `View`: a title, one line of news or a
  warning, and rows or a message. It decides which warning comes first.
- `src/ui/` draws a `View` and finds out what a finger touches. Both use the same layout,
  so a tap lands on what is drawn there.

The [menu crate](../../crates/menu/README.md) only knows how to move through a menu.

## Tests

`just --justfile apps/firmware/justfile test` runs them all. They need no hardware, no
Docker and no network.

| Tests | What they run |
|---|---|
| Unit tests in `src/` | One piece at a time, with fake buses, pins and clocks |
| `tests/runtime/` | The whole program, with facts injected instead of hardware |
| `tests/display/` | Every kind of screen, compared with a stored picture; the bytes sent to the panel |
| `tests/cli.rs`, `tests/termination.rs` | The program itself: `--version`, stopping |
| `tests/led_frame.rs` | The bytes of an LED frame, from a file that a board test clocks through the circuit |
| `tests/yocto_manifest.rs`, `tests/yocto_manifest_image.rs` | The image: same dependencies, same settings as the code expects |

`FirmwareHarness` starts the real loop without devices. Its calls wait until the loop has
handled what they sent, so tests need no pauses:

| Call | What it does |
|---|---|
| `trigger(event)` | Reports a fact, as an adapter would |
| `tap(point)` | Touches the screen and lets go |
| `report(event)` | Reports the result of a module's work |
| `until(condition)` | Waits for a state |
| `module::<Updates>()` | Gives the facade of a module |

After an intended change of a screen, write the pictures again and **look at each one**:

```sh
cargo test --package firmware --test display rewrite_the_screenshots -- --ignored
```

If `main-menu.png` changed, run `just cad` too and commit its output: the pictures of the case show
this menu.

The Linux adapters themselves (`linux_gpio`, `linux_i2c`, `linux_spi`, NetworkManager) run
only on a board.

## Tuning

Some values can only be chosen on a real board: how often the sensors are read, how long a
retry waits, which colour an LED takes first. They stand together in `src/tuning/mod.rs`,
with their range and the variable that changes them:

```rust
tuning! {
    /// The touch controller.
    touch: TouchTuning {
        /// How often the controller's interrupt line is looked at.
        poll_interval: 20 ms in 5..=100 from "FIRMWARE_TOUCH_POLL_INTERVAL_MS";
    }
}
```

**To change one on a board**, edit `/etc/default/firmware`. It lists every variable with its
default, commented out. The board has no login and its system is read-only, so put the memory
card into another computer.

- A changed value is written to the log.
- An unknown name gives a warning.
- A value that is not a number, or out of range, stops the program at its start, and the
  screen stays dark. The error in the log names the variable and its range.

The log comes out of the [serial console](../../docs/host.md#serial-console).

**To add one**, add its line above. A test then prints the text that
[`firmware.env`](yocto/meta-firmware/recipes-firmware/firmware/files/firmware.env) needs.

## Rules that tools enforce

| Rule | Tool |
|---|---|
| Times stand in `src/tuning/`. A limit of a protocol or a network may be a constant, with a reason | ast-grep `no-hardcoded-timing` |
| Pin numbers stand in `src/hardware/pins.rs` | ast-grep `pins-only-in-pins` |
| Hardware code knows no menu, module or loop | ast-grep `hardware-no-application-policy` |
| Only `src/tuning/` reads the environment, only `src/events/` creates event channels, nothing runs another program | Clippy |
| The pins, the buses, the sensor table and the LED limits match the board | Tests in [`hardware/shared`](../../hardware/shared/README.md) |
