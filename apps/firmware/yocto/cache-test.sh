#!/usr/bin/env bash
# Exercise cache.sh on the cache a stopped build leaves behind, against a stand-in registry.
set -euo pipefail
script="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/cache.sh"
fixture=$(mktemp -d)
trap 'rm -rf "$fixture"' EXIT
cd "$fixture"
cases=0

# `oras` with a folder as its registry: one folder of parts per tag, whose name is the digest.
# Like a registry, it refuses uppercase references.
export REGISTRY_FOLDER="$fixture/registry"
mkdir bin registry
cat > bin/oras <<'STUB'
#!/usr/bin/env bash
set -euo pipefail
operation="$1" reference="$2"
[[ "$reference" == "${reference,,}" ]]
case "$operation" in
    resolve) cd "$REGISTRY_FOLDER/${reference##*:}" 2>/dev/null && basename "$PWD" ;;
    pull) cp "$REGISTRY_FOLDER/${reference##*@}"/* "$4" ;;
    push)
        folder="$REGISTRY_FOLDER/${reference##*:}"
        rm -rf "$folder" && mkdir "$folder"
        cp cache.part-* "$folder"
        ;;
esac
STUB
chmod +x bin/oras
export PATH="$fixture/bin:$PATH"

run_cache() { YOCTO_CACHE_DIR="$1" YOCTO_CACHE_PART_SIZE=4K bash "$script" "${@:2}"; }

files_in() { (cd "$1" && find . -type f -printf '%P\n' | LC_ALL=C sort); }

expect() {
    local subject=$1 actual=$2 expected=$3
    [[ "$actual" == "$expected" ]] || {
        printf 'Unexpected %s:\n%s\nexpected:\n%s\n' "$subject" "$actual" "$expected" >&2
        exit 1
    }
    cases=$((cases + 1))
}

add_files() {
    local path
    for path in "$@"; do
        mkdir -p "$(dirname "$path")"
        printf 'content of %s\n' "$path" > "$path"
    done
}

toolchain=sstate-cache/ab/cd/sstate:llvm-native:x86_64-linux:22.1.3:r0:x86_64:14:abcd_populate_sysroot.tar.zst
system=sstate-cache/ef/01/sstate:zlib:cortexa53-poky-linux:1.3.2:r0:cortexa53:14:ef01_package.tar.zst
finished=(
    downloads/git2/example.git/HEAD
    downloads/gmp-6.3.0.tar.bz2
    downloads/gmp-6.3.0.tar.bz2.done
    "$toolchain" "$toolchain.siginfo"
    "$system" "$system.siginfo"
)
# BitBake writes an sstate archive under its final name plus eight random
# characters, and a download under its final name plus `.tmp`. It keeps a
# download with the wrong checksum under a name that says so.
unfinished=(
    downloads/linux.tar.xz.tmp downloads/linux.tar.xz.lock
    downloads/pigz-2.8.tar.gz_bad-checksum_6aba795dcc92da3ae71ca2cdb34a4d36
    "${toolchain}x7_k2ab9" "${system}q0zz81mn" "$system.lock"
)
(mkdir saved && cd saved && add_files "${finished[@]}" "${unfinished[@]}")

# A missing cache is an error, so that a cold build shows in the log.
if run_cache empty restore ghcr.io/example/cache >/dev/null 2>&1; then
    printf 'Restoring a missing cache incorrectly succeeded\n' >&2
    exit 1
fi
cases=$((cases + 1))

# Only finished work survives a save and a restore on a fresh runner.
run_cache saved save ghcr.io/Example/cache
run_cache restored restore ghcr.io/example/cache
expect "restored files" "$(files_in restored)" "$(printf '%s\n' "${finished[@]}" | LC_ALL=C sort)"
expect "content" "$(cat "restored/$toolchain")" "content of $toolchain"

# Compilers and native tools are kept apart from the rest.
run_cache toolchain restore ghcr.io/example/cache toolchain
expect "toolchain files" "$(files_in toolchain)" "$toolchain"$'\n'"$toolchain.siginfo"

# Unchanged content gives the same parts again, whatever its order on disk or its timestamps.
stored=$(cat registry/v1-linux-amd64-sources/* | tar --list | sed 's:/$::')
expect "archive order" "$stored" "$(sort <<< "$stored")"
cp -r registry registry-before
find saved -exec touch -d '2001-01-01' {} +
run_cache saved save ghcr.io/example/cache
expect "second save" "$(diff -r registry-before registry 2>&1 || true)" ""

# One missing group fails the restore without losing the others.
rm -r registry/v1-linux-amd64-toolchain
if run_cache partial restore ghcr.io/example/cache >/dev/null 2>&1; then
    printf 'Restoring an incomplete cache incorrectly succeeded\n' >&2
    exit 1
fi
expect "partly restored file" "$(cat "partial/$system")" "content of $system"

printf 'Yocto cache: %s cases passed\n' "$cases"
