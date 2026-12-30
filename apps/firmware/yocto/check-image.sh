#!/usr/bin/env bash
# Check that a built image holds what its recipes name: every package and driver, every
# overlay, and the boot settings at the end of config.txt. Its boot files must know the
# newest board of the Raspberry Pi 4 Model B.
#
# Usage: check-image.sh DEPLOY_FOLDER IMAGE
#
# DEPLOY_FOLDER is where BitBake leaves the image, the list of the packages in it
# (IMAGE.manifest) and the files it copied to the boot partition.
set -euo pipefail

[[ $# == 2 ]] || {
    echo "usage: check-image.sh DEPLOY_FOLDER IMAGE" >&2
    exit 2
}
deploy="$1"
manifest="$deploy/$2.manifest"
boot_settings="$deploy/bootfiles/config.txt"
recipes="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
image_recipe="$recipes/meta-firmware/recipes-core/images/firmware-image.bb"
configuration="$recipes/kas/firmware.yml"
# The 4B of revision 1.5 needs boot files from this day on: Raspberry Pi PCN 45, release 3
# (6 November 2026), page 4.
oldest_boot_files=20260517
complaints=0

complain() {
    echo "error: $*" >&2
    complaints=$((complaints + 1))
}

stop() {
    echo "error: $*" >&2
    exit 1
}

# Everything a BitBake file sets or appends to a variable, one assignment a line.
assigned() {
    local file=$1 variable=$2 values
    values=$(sed -e ':join' -e '/\\$/ { N; s/\\\n/ /; b join' -e '}' "$file" |
        sed -n "s/^ *$variable *[+.]\{0,1\}= *\"\(.*\)\"\$/\1/p")
    [[ -n "$values" ]] || stop "no $variable in ${file##*/}"
    printf '%s\n' "$values"
}

# The package of a driver has the kernel version behind its name. Without the digit,
# kernel-module-brcmfmac would also be found in kernel-module-brcmfmac-cyw-6.18.33-v8.
has_package() {
    local name=$1
    if [[ "$name" == kernel-module-* ]]; then name+='-[0-9][^ ]*'; fi
    grep --quiet "^$name " "$manifest"
}

for file in "$manifest" "$boot_settings"; do
    [[ -f "$file" ]] || stop "$file is missing"
done
packages=$(assigned "$image_recipe" IMAGE_INSTALL:append)
overlays=$(assigned "$configuration" RPI_KERNEL_DEVICETREE_OVERLAYS)
settings=$(assigned "$configuration" RPI_EXTRA_CONFIG | tr -d '\n')
settings=$(printf '%b' "$settings") # BitBake writes a line end as the characters \n.

for package in $packages; do
    has_package "$package" || complain "the image has no package $package"
done
for overlay in $overlays; do
    [[ -s "$deploy/${overlay##*/}" ]] || complain "the image has no $overlay"
done
# The layer leaves a stamp named after the day of its boot files.
boot_files=$(cd "$deploy/bootfiles" && compgen -G 'rpi-bootfiles-*.stamp' | sort | head -n 1) ||
    complain "the image has no stamp of its boot files"
boot_files=${boot_files//[!0-9]/}
[[ -z "$boot_files" || "$boot_files" -ge $oldest_boot_files ]] ||
    complain "the boot files of $boot_files are older than $oldest_boot_files"
[[ $'\n'"$(< "$boot_settings")" == *$'\n'"$settings" ]] ||
    complain "config.txt does not end with RPI_EXTRA_CONFIG of kas/firmware.yml"

[[ $complaints == 0 ]] || exit 1
echo "the image holds its $(wc -w <<< "$packages") packages," \
    "$(wc -w <<< "$overlays") overlays and $(wc -l <<< "$settings") boot settings"
