# Development

Work inside the [development container](../.devcontainer/README.md). It has Rust, Python,
KiCad, Blender and every checker in the right version.

## Commands

`just --list` shows the commands for the whole repository:

| Command | What it does | When |
|---|---|---|
| `just precommit` | Formatting, lints and tests of every part. No pictures, no board generation | Before every commit. The Git hook runs it |
| `just quality` | Formatting, lints and pattern rules only | While you work |
| `just generate` | Writes the board, then the case, with their pictures and order files | After a hardware change |
| `just check` | Everything above, and the firmware linked for the Pi | Before a pull request that touches several parts |
| `just dependencies` | Known security problems, licences and unused dependencies. Needs a network | After a dependency change |

Every app, crate and hardware folder has its own `justfile`. Use it for a shorter loop:

```sh
just --justfile hardware/pcb/justfile --list
just --justfile crates/chess/justfile check
just --justfile hardware/shared/justfile check
```

The root `justfile` only calls these recipes.

## Changing the hardware

Change the source, then generate. Never edit a file under `generated/`.

| To change | Edit | Then run |
|---|---|---|
| A size, a place, a part or a pin | `hardware/shared` | `just --justfile hardware/shared/justfile check`, then `just generate` |
| The circuit or its copper | `hardware/pcb/board`, `hardware/pcb/components` | `just pcb` |
| A printed part | `hardware/cad/components` | `just --justfile hardware/cad/justfile test-native`, then `just cad` |

- The Pi's pins and the LED limits also stand in `apps/firmware/src/hardware`, written by
  hand in `pins.rs` and `leds/`. Change both sides. Shared tests compare them.
- After a change of the circuit on purpose, run
  `just --justfile hardware/pcb/justfile record-board`. It records the circuit, its parts
  and its placement, so that a change by accident fails a test.
- `test-native` runs the Blender tests on a stand-in board. It needs no board export and
  makes no pictures.
- The case is built around the exported board. `just cad` checks that export first and
  writes it again when it is missing or older than its source.
- A generation that fails keeps the previous output.

Each board generation runs KiCad's rule check and electrical check, the copper checks and
the circuit simulations, and stops at the first failure. The
[PCB README](../hardware/pcb/README.md) and the [CAD README](../hardware/cad/README.md)
explain the steps.

`just pcb-release prototype` and `just pcb-release proven` list what is open before an
order. They exit with an error while something is open. They order and upload nothing.

## Quality checks

Each rule has one owner: a maintained tool with its configuration in this repository.

| Owner | Enforces | Run by |
| --- | --- | --- |
| Rustfmt, Clippy, rustdoc | Rust formatting, lints and documentation. Policy: [`Cargo.toml`](../Cargo.toml), [`clippy.toml`](../clippy.toml) | each Rust package's `quality` recipe |
| Ruff and basedpyright | Python formatting, lints and strict types. Policy: [`pyproject.toml`](../pyproject.toml) and the `pyrightconfig.json` files | each Python package's `quality` recipe |
| Repository tools | Pin and timing rules, borders between crates, shell and workflow checks, spelling, text format, dependencies | [`tooling/quality`](../tooling/quality/README.md) |

**To add a pattern rule**, write `tooling/ast-grep/rules/<id>.yml` and examples in
`tooling/ast-grep/rule-tests/<id>-test.yml`. The
[quality README](../tooling/quality/README.md#adding-a-pattern-rule) shows how.

**Exceptions** stay small and give a reason:

- Rust: `#[allow]` or `#[expect]` on the smallest item, with `reason = "..."`. A lint
  allowed for the whole workspace has its reason beside it.
- Python: `# noqa` or a Ruff rule for one file, with a reason.
- Pattern rules: a comment that says why, then `// ast-grep-ignore: <id>`. For a whole path,
  an `ignores` entry with a comment.

`apps/firmware/yocto/Cargo.toml` is a separate workspace without these lints.
`just --justfile apps/firmware/justfile yocto-check` checks that it compiles.

## CI

Every pull request runs the checks for the parts it touches. The
[workflow guide](../.github/workflows/README.md) says which ones, and in which order. Branch
protection asks for one job, `Required checks`.

- The hardware job generates the board and the case, and keeps both as artifacts.
- A pull request that changes the board gets a comment with the difference.
- The firmware job links the real program for the Pi and checks the image recipes.
- The complete image is built once a week, by hand, and for a release. It takes hours.

## The image and a release

| Command | What it does |
|---|---|
| `just firmware-binary` | Links the firmware for the Pi |
| `just firmware-check` | Reads the image recipes and plans the build, without building. Needs Docker |
| `just firmware` | Builds the image, checks what is in it and puts it into `dist/firmware`. Needs Docker |
| `just firmware-update-crates` | Writes the crate list of the image again, after a change of `apps/firmware/yocto/Cargo.lock` |

To release a version:

1. Set the same version in `Cargo.toml` and `apps/firmware/yocto/Cargo.toml`.
2. Refresh both lockfiles, then run `just firmware-update-crates`.
3. Tag the commit `v<version>`. The image build refuses a tag or a manifest that differs.
   A suffix such as `-rc1` makes it a pre-release.

A board compares its own version with the tag of the latest release.

## Reading the output

The container has readers for the generated files:

| File | Reader |
|---|---|
| KiCad project | KiCad: `pcbnew`, `eeschema` |
| Gerber and drill files | `gerbv`, `gerbview` |
| PDF | `pdfinfo`, `pdftotext`, `pdftoppm` |
| JSON reports | `jq` |

```sh
jq '.electrical_checks' hardware/pcb/generated/manifest.json
gerbv hardware/pcb/generated/fabrication/chess-board-F_Cu.gbr hardware/pcb/generated/fabrication/chess-board-Edge_Cuts.gbr
```
