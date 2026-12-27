SUMMARY = "System settings of the board's image"
DESCRIPTION = "Hardware watchdog, logs in memory, and saved state on the data partition."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = " \
    file://data-partition.conf \
    file://journald.conf \
    file://networkmanager.conf \
    file://watchdog.conf \
"
S = "${UNPACKDIR}"

inherit allarch features_check
REQUIRED_DISTRO_FEATURES = "systemd usrmerge"

do_install() {
    install -D -m 0644 "${S}/data-partition.conf" "${D}${systemd_system_unitdir}/var-volatile-lib.service.d/50-data-partition.conf"
    install -D -m 0644 "${S}/journald.conf" "${D}${systemd_unitdir}/journald.conf.d/50-firmware.conf"
    install -D -m 0644 "${S}/networkmanager.conf" "${D}${nonarch_libdir}/NetworkManager/conf.d/50-firmware.conf"
    install -D -m 0644 "${S}/watchdog.conf" "${D}${systemd_unitdir}/system.conf.d/50-firmware.conf"
}

FILES:${PN} = "${nonarch_libdir}"
