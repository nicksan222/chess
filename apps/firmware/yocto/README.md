# Yocto

| Path | Purpose |
| --- | --- |
| `kas/firmware.yml` | Pinned Yocto layers and build configuration |
| `meta-firmware/` | Firmware package and flashable image recipes |
| `Cargo.toml`, `Cargo.lock` | Isolated manifest so BitBake resolves only the firmware graph |
| `cache.sh` | Saves and restores the build cache in an OCI registry |

Build the image from the repository root:

```sh
just --justfile apps/firmware/justfile image
```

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

`cache.sh` (GNU tar, split and ORAS 1.3.4) keeps three tags:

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

With ORAS installed and authenticated, run the same operations locally:

```sh
just --justfile apps/firmware/justfile cache-restore ghcr.io/<owner>/<repo>/yocto-cache
just --justfile apps/firmware/justfile cache-save ghcr.io/<owner>/<repo>/yocto-cache
```

## Source downloads

Source archives come from the [Yocto Project mirror](https://downloads.yoctoproject.org/mirror/sources/)
first and from their own site second. BitBake checks both against the checksum
in the recipe.

A "checksum mismatch" is not proof that an archive changed. When a site answers
with an error page, BitBake 2.18 keeps that page as a partial download, resumes
the mirror's copy on top of it and reports the checksum of the mixture. Compare
the site, the mirror and the recipe before touching a checksum.
