SUMMARY = "Flashable Raspberry Pi firmware"
LICENSE = "MIT"

require recipes-core/images/core-image-minimal.bb

# The board loses its power without a shutdown, so the system is never written.
# firmware.wks adds a partition for what has to be saved.
IMAGE_FEATURES += "read-only-rootfs"
WKS_FILE = "firmware.wks"

# The machine only recommends its drivers and Wi-Fi firmware, and the build goes
# on without a missing recommendation. Named here, a missing package stops it.

# The firmware service, the trust store its HTTPS client verifies TLS against,
# the system settings, and the repair of the data partition after a power cut.
IMAGE_INSTALL:append = " \
    ca-certificates \
    e2fsprogs-e2fsck \
    firmware \
    firmware-system \
"

# Buses of the screen, LEDs, sensors and touch, the backlight, and the Pi's
# low-voltage report. The designware and dw drivers are for the I2C and SPI blocks
# of the Pi 5; its PWM driver is built into the kernel.
IMAGE_INSTALL:append = " \
    kernel-module-i2c-designware-platform \
    kernel-module-i2c-dev \
    kernel-module-i2c-gpio \
    kernel-module-pwm-bcm2835 \
    kernel-module-raspberrypi-hwmon \
    kernel-module-spi-bcm2835 \
    kernel-module-spi-bcm2835aux \
    kernel-module-spi-dw-mmio \
    kernel-module-spidev \
"

# Wi-Fi of every supported model: bcm43430 is the 3B; bcm43455 the 3B+, 3A+,
# 4B and 5; the Zero 2 W has a bcm43436 or bcm43436s and finds it through links in
# bcm43430. The driver asks for its -cyw or -wcc part only once it sees the chip,
# so no package depends on them.
IMAGE_INSTALL:append = " \
    kernel-module-brcmfmac \
    kernel-module-brcmfmac-cyw \
    kernel-module-brcmfmac-wcc \
    linux-firmware-rpidistro-bcm43430 \
    linux-firmware-rpidistro-bcm43436 \
    linux-firmware-rpidistro-bcm43436s \
    linux-firmware-rpidistro-bcm43455 \
    wireless-regdb-static \
"

# The Wi-Fi stack the firmware provisions through NetworkManager. For the hotspot
# it needs dnsmasq, nft and the kernel parts of the nft rules it writes.
IMAGE_INSTALL:append = " \
    dnsmasq \
    kernel-module-nft-chain-nat \
    kernel-module-nft-ct \
    kernel-module-nft-masq \
    kernel-module-nft-reject-ipv4 \
    networkmanager-daemon \
    networkmanager-wifi \
    nftables \
    wpa-supplicant \
"

# A compressed SD card image plus a block map for fast flashing with bmaptool.
IMAGE_FSTYPES:append = " wic.xz wic.bmap"
