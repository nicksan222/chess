# Yocto

| Path | Purpose |
| --- | --- |
| `kas/firmware.yml` | Pinned Yocto layers and build configuration |
| `meta-firmware/` | Firmware package and flashable image recipes |
| `Cargo.toml`, `Cargo.lock` | Isolated manifest so BitBake resolves only the firmware graph |
| `check-image.sh` | Compares a built image with the recipes |
| `cache.sh` | Saves and restores the build cache in an OCI registry |

Build the image from the repository root:

```sh
just --justfile apps/firmware/justfile image
```

It takes hours. `just --justfile apps/firmware/justfile image-check` reads the
recipes and plans the same build without running it.

A build ends with a check of what is in the image: every package, driver and overlay
that the recipes name, and the boot settings at the end of `config.txt`. It also refuses
boot firmware from before 17 May 2026, which cannot start the newest 4 Model B: some have
a second memory chip. The list of all packages is kept as
`dist/firmware/firmware-rpi.manifest`.

## The image

One 64-bit image is built for the Raspberry Pi 4B (the reference), 3B, 3B+, 3A+,
Zero 2 W and 5. Nobody has started it on a Pi 5 yet.

| Partition | Mounted at | Holds |
| --- | --- | --- |
| `boot` | `/boot`, read-only | Boot firmware, `config.txt`, kernel, overlays |
| `root` | `/`, read-only | The system |
| `data`, 256 MB | `/var/lib` | Settings in `firmware/`, Wi-Fi connections in `NetworkManager/` |

The board's switch cuts the power without a shutdown, so only `data` is ever
written. It has a journal, and is checked and repaired at every start. If it
cannot be repaired the board still starts, with its settings in memory. Logs are
always in memory.

To change `/etc/default/firmware` on a finished card, mount its `root` partition
on another Linux computer. The image has no login.

`firmware.service` starts the firmware again whenever it ends, and when it has
not reported to systemd for 15 seconds. The Pi's own watchdog resets the Pi when
systemd itself stops answering.

### Adding hardware support

- Name kernel modules and Wi-Fi firmware in `firmware-image.bb`. The image build
  stops on a name that has no package. A dry run does not know which kernel
  modules exist, so only a full build finds a wrong module name.
- Name overlays in `kas/firmware.yml`, next to the `config.txt` lines that use
  them. The kernel build stops on one it does not have.
- Add drivers that are built into the kernel to its `.bbappend`. They have no
  package.
- `../tests/yocto_manifest_image.rs` lists all of these. It fails when one is no
  longer named, or when the `config.txt` lines change their order.

## Crate metadata

BitBake fetches crates offline from the list in `firmware-crates.inc`, which is
generated. After changing `yocto/Cargo.lock`, regenerate it inside the
development container (no nested Docker needed):

```sh
just --justfile apps/firmware/justfile update-crates
```

## Build caching

Local builds reuse `.cache/yocto/downloads` and `.cache/yocto/sstate-cache`.

CI stores the same directories in `ghcr.io/<owner>/<repo>/yocto-cache` using
`GITHUB_TOKEN`; no extra secret is needed.
[GHCR storage and bandwidth are currently free](https://docs.github.com/en/billing/concepts/product-billing/github-packages)
and do not expire like the Actions cache.

`cache.sh` (GNU tar, split and ORAS) keeps three tags:

- `v1-linux-amd64-toolchain`: compilers and native tools, which rarely change.
- `v1-linux-amd64-system`: the rest of sstate.
- `v1-linux-amd64-sources`: downloads.

Archives are sorted, with normalized timestamps, ownership and permissions,
and split into 1 GiB parts. The registry reuses unchanged parts, so an
application change does not re-upload the toolchain. Fresh runners still
download and unpack all three groups.

CI behavior:

- Only `main` updates the shared cache, and main builds run one at a time.
- The job stops early when it cannot install ORAS or log in to the registry,
  because a build without the cache does not finish in time. Failing to restore,
  save or prune the cache does not fail the build.
- The image step is limited to four hours. Any remaining build container is
  then stopped and the completed tasks are saved, even after a failure. A
  timed-out build still fails and publishes no image; the next main run reuses
  its completed tasks.
- Step limits add up to less than the six-hour job limit, leaving up to 45
  minutes for the cache upload.
- Cleanup keeps the three tags and the six most recent untagged versions;
  files inside the tagged snapshots are never pruned by age.
- If the registry cache is missing or cannot be restored, the build compiles
  from scratch.

A build from scratch needs more than one run. On hosted runners, thirteen builds
without a cache between 24 October and 14 December 2026 were all stopped at the
four-hour limit, with 3,585 to 5,925 of 5,981 tasks started. The longest chain
is `llvm-native` (over two hours), then `rust-native`, then the firmware. The
time of a build that starts from the cache has not been measured yet.

Start a build by hand with:

```sh
gh workflow run firmware.yml --ref main
```

While the cache is empty, start it again after the first run was stopped: the
second one goes on from the tasks that the first one saved. A build of another
branch reads the cache of `main` but saves nothing, so it most likely does not
finish until `main` has filled the cache.

With ORAS installed and authenticated, run the same operations locally:

```sh
just --justfile apps/firmware/justfile cache-restore ghcr.io/<owner>/<repo>/yocto-cache
just --justfile apps/firmware/justfile cache-save ghcr.io/<owner>/<repo>/yocto-cache
```

## Source downloads

Source archives come from the [Yocto Project mirror](https://downloads.yoctoproject.org/mirror/sources/)
first and from their own site second. BitBake checks both against the checksum
in the recipe. The mirror does not have the Raspberry Pi firmware archive and
some of the crates; these come from GitHub and crates.io.

Git repositories come from their own site first. The mirror has a copy of most of
them, but not of those for the Raspberry Pi, such as its kernel.

A "checksum mismatch" is not proof that an archive changed. When a site answers
with an error page, BitBake keeps that page as a partial download, resumes
the mirror's copy on top of it and reports the checksum of the mixture. Compare
the site, the mirror and the recipe before touching a checksum.
