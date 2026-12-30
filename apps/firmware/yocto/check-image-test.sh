#!/usr/bin/env bash
# Exercise check-image.sh on invented images, a good one and broken ones.
set -euo pipefail
script="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/check-image.sh"
fixture=$(mktemp -d)
trap 'rm -rf "$fixture"' EXIT
cd "$fixture"
cases=0

# Recipes for a small image. The script reads the ones beside itself.
image_recipe=yocto/meta-firmware/recipes-core/images/firmware-image.bb
mkdir -p yocto/kas "$(dirname "$image_recipe")"
cp "$script" yocto/
cat > "$image_recipe" <<'RECIPE'
SUMMARY = "Example"
IMAGE_FEATURES += "read-only-rootfs"
IMAGE_INSTALL:append = " \
    dnsmasq \
    kernel-module-brcmfmac \
"
IMAGE_INSTALL:append = " \
    kernel-module-brcmfmac-cyw \
"
RECIPE
cat > yocto/kas/firmware.yml <<'CONFIGURATION'
local_conf_header:
  firmware: |
    RPI_KERNEL_DEVICETREE_OVERLAYS = " \
        overlays/overlay_map.dtb \
        overlays/pwm.dtbo \
    "
    RPI_EXTRA_CONFIG = "dtoverlay=\n"
    # The screen's backlight.
    RPI_EXTRA_CONFIG .= "dtoverlay=pwm,pin=13\n"
    RPI_EXTRA_CONFIG .= "[pi3]\narm_freq=800\n"
CONFIGURATION

# What BitBake leaves in its deploy folder after building them.
mkdir -p good/bootfiles
echo overlay | tee good/overlay_map.dtb > good/pwm.dtbo
cat > good/example.manifest <<'MANIFEST'
base-files raspberrypi_armv8 3.0.14
dnsmasq cortexa53 2.92
dnsmasq-doc cortexa53 2.92
example-dnsmasq cortexa53 1.0
kernel-module-brcmfmac-6.18.33-v8 raspberrypi_armv8 6.18.33+git0
kernel-module-brcmfmac-cyw-6.18.33-v8 raspberrypi_armv8 6.18.33+git0
MANIFEST
cat > good/bootfiles/config.txt <<'SETTINGS'
enable_uart=1
dtoverlay=
dtoverlay=pwm,pin=13
[pi3]
arm_freq=800

SETTINGS
touch good/bootfiles/rpi-bootfiles-20260517.stamp

expect() {
    local subject=$1 actual=$2 expected=$3
    [[ "$actual" == "$expected" ]] || {
        printf 'Unexpected %s:\n%s\nexpected:\n%s\n' "$subject" "$actual" "$expected" >&2
        exit 1
    }
    cases=$((cases + 1))
}

# Runs a check that has to fail and prints what it complains about.
complaints() {
    local output
    if output=$(bash "$@" 2>&1); then
        printf 'A broken image incorrectly passed: %s\n' "$*" >&2
        exit 1
    fi
    printf '%s\n' "$output"
}

# Expects one complaint once a command, run in its folder, has broken the good image.
expect_complaint() {
    local complaint=$1 output
    shift
    rm -rf broken
    cp -r good broken
    (cd broken && "$@")
    output=$(complaints yocto/check-image.sh broken example)
    expect "complaint after $*" "$output" "error: $complaint"
}

expect "result for the good image" "$(bash yocto/check-image.sh good example)" \
    "the image holds its 3 packages, 2 overlays and 4 boot settings"

# No package with a similar name replaces one, and no other part of a driver does.
expect_complaint "the image has no package dnsmasq" \
    sed -i '/^dnsmasq /d' example.manifest
expect_complaint "the image has no package kernel-module-brcmfmac" \
    sed -i '/^kernel-module-brcmfmac-6/d' example.manifest
expect_complaint "the image has no overlays/pwm.dtbo" rm pwm.dtbo
expect_complaint "the image has no overlays/pwm.dtbo" truncate --size 0 pwm.dtbo

# The boot firmware reads the lines in order, and a later one overrules an earlier one.
boot_complaint="config.txt does not end with RPI_EXTRA_CONFIG of kas/firmware.yml"
expect_complaint "$boot_complaint" sed -i 's/pin=13/pin=12/' bootfiles/config.txt
expect_complaint "$boot_complaint" sed -i '/^arm_freq/d' bootfiles/config.txt
expect_complaint "$boot_complaint" sed -i 's/^dtoverlay=$/#&/' bootfiles/config.txt
expect_complaint "$boot_complaint" sed -i '$ a dtoverlay=pwm,pin=12' bootfiles/config.txt

# A new Raspberry Pi 4 Model B does not start with older boot files.
stamp=bootfiles/rpi-bootfiles-20260517.stamp
expect_complaint "the image has no stamp of its boot files" rm "$stamp"
expect_complaint "the boot files of 20260516 are older than 20260517" \
    mv "$stamp" bootfiles/rpi-bootfiles-20260516.stamp

expect_complaint "broken/example.manifest is missing" rm example.manifest
expect_complaint "broken/bootfiles/config.txt is missing" rm bootfiles/config.txt

# Recipes that are read as empty would let every image pass.
for variable in IMAGE_INSTALL:append RPI_KERNEL_DEVICETREE_OVERLAYS RPI_EXTRA_CONFIG; do
    rm -rf renamed
    cp -r yocto renamed
    find renamed -type f -name 'firmware*' -exec sed -i "s/$variable/OTHER/" {} +
    expect "complaint without $variable" \
        "$(complaints renamed/check-image.sh good example | cut -d ' ' -f 1-3)" \
        "error: no $variable"
done

# The real recipes are read from their first name to their last.
mkdir -p empty/bootfiles
touch empty/example.manifest empty/bootfiles/config.txt
missing=$(complaints "$script" empty example)
for name in "package ca-certificates" "package kernel-module-spidev" "package wpa-supplicant" \
    overlays/overlay_map.dtb overlays/vc4-kms-v3d-pi5.dtbo; do
    expect "number of complaints about $name" \
        "$(grep --count --line-regexp "error: the image has no $name" <<< "$missing")" 1
done
expect "last complaint about the empty image" "$(tail -n 1 <<< "$missing")" "error: $boot_complaint"

printf 'Image check: %d cases passed\n' "$cases"
