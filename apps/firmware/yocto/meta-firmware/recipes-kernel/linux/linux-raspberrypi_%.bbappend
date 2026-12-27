# A driver that is built into the kernel has no package that the image could ask
# for by name, so a kernel without one of these must not build.
BUILT_IN_DRIVERS = "CONFIG_BCM2835_WDT CONFIG_EXT4_FS CONFIG_I2C_BCM2835"

do_configure:append() {
    for driver in ${BUILT_IN_DRIVERS}; do
        grep --quiet "^$driver=y$" "${B}/.config" || bbfatal "$driver is not built into the kernel"
    done
}
