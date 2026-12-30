//! What the Yocto image has to contain and set, by name. The build stops on a
//! named package, module or overlay that does not exist; these tests stop a change
//! that no longer names it. `docs/host.md` explains the boot lines and drivers.

#![allow(clippy::panic, reason = "a test helper panics to report a failure")]

use std::path::Path;

use firmware::{
    board::{
        BACKLIGHT_PWM_CHANNEL, BACKLIGHT_PWM_LABEL, DEVICE_TREE, DISPLAY_SPI, GPIO_CHIP,
        HWMON_CLASS, LED_SPI, PWM_CLASS, SENSOR_BUS, TOUCH_BUS,
    },
    hardware::pins::{BoardPins, GPIO},
};

const PACKAGE: &str = env!("CARGO_MANIFEST_DIR");
const CONFIGURATION: &str = "yocto/kas/firmware.yml";
const IMAGE: &str = "yocto/meta-firmware/recipes-core/images/firmware-image.bb";
const KERNEL: &str = "yocto/meta-firmware/recipes-kernel/linux/linux-raspberrypi_%.bbappend";
const PARTITIONS: &str = "yocto/meta-firmware/files/wic/firmware.wks";
const SERVICE: &str = "yocto/meta-firmware/recipes-firmware/firmware/files/firmware.service";
const SYSTEM_RECIPE: &str = "yocto/meta-firmware/recipes-core/firmware-system/firmware-system.bb";
const SYSTEM_SETTINGS: &str = "yocto/meta-firmware/recipes-core/firmware-system/files";

/// Modules behind the devices the firmware opens: installed, and loaded at boot. The Pi 5
/// has two of its own, for the I2C and SPI blocks of its RP1 chip.
const DRIVERS: [&str; 9] = [
    "i2c-designware-platform",
    "i2c-dev",
    "i2c-gpio",
    "pwm-bcm2835",
    "raspberrypi-hwmon",
    "spi-bcm2835",
    "spi-bcm2835aux",
    "spi-dw-mmio",
    "spidev",
];

/// Drivers without a module: the watchdog, the file system and the sensors' bus, and the
/// RP1 chip of the Pi 5 with its PWM.
const BUILT_IN_DRIVERS: [&str; 5] = [
    "CONFIG_BCM2835_WDT",
    "CONFIG_EXT4_FS",
    "CONFIG_I2C_BCM2835",
    "CONFIG_MFD_RP1",
    "CONFIG_PWM_RP1",
];

/// Installed besides the drivers.
const PACKAGES: [&str; 21] = [
    "ca-certificates",
    "dnsmasq",
    "e2fsprogs-e2fsck",
    "firmware",
    "firmware-system",
    "kernel-module-brcmfmac",
    "kernel-module-brcmfmac-cyw",
    "kernel-module-brcmfmac-wcc",
    "kernel-module-nft-chain-nat",
    "kernel-module-nft-ct",
    "kernel-module-nft-masq",
    "kernel-module-nft-reject-ipv4",
    "linux-firmware-rpidistro-bcm43430",
    "linux-firmware-rpidistro-bcm43436",
    "linux-firmware-rpidistro-bcm43436s",
    "linux-firmware-rpidistro-bcm43455",
    "networkmanager-daemon",
    "networkmanager-wifi",
    "nftables",
    "wireless-regdb-static",
    "wpa-supplicant",
];

/// `overlay_map` replaces `vc4-kms-v3d` on the 4B and the 5. The boot firmware of a Pi 5
/// adds `bcm2712d0` by itself.
const OVERLAYS: [&str; 9] = [
    "overlays/overlay_map.dtb",
    "overlays/bcm2712d0.dtbo",
    "overlays/i2c-gpio.dtbo",
    "overlays/pwm.dtbo",
    "overlays/spi0-1cs.dtbo",
    "overlays/spi1-1cs.dtbo",
    "overlays/vc4-kms-v3d.dtbo",
    "overlays/vc4-kms-v3d-pi4.dtbo",
    "overlays/vc4-kms-v3d-pi5.dtbo",
];

/// The end of `config.txt`. Each line acts on the ones before it, so the order
/// counts.
const BOOT_LINES: [&str; 21] = [
    "dtoverlay=",
    "dtparam=strict_gpiod",
    "force_eeprom_read=0",
    "dtoverlay=spi0-1cs",
    "dtoverlay=spi1-1cs",
    "dtoverlay=pwm,pin=13,func=4",
    "dtoverlay=i2c-gpio,bus=7,i2c_gpio_sda=23,i2c_gpio_scl=24,i2c_gpio_delay_us=6",
    "dtoverlay=",
    "dtparam=audio=off",
    "gpio=23,24=pu",
    "arm_64bit=1",
    "[pi3]",
    "arm_freq=800",
    "[pi02]",
    "arm_freq=800",
    "[pi4]",
    "arm_freq=1000",
    "[pi5]",
    "arm_freq=1500",
    "dtparam=uart0_console",
    "[all]",
];

/// The device behind a header line that the Pi's processor wires to one of its own
/// blocks, by BCM number: I2C1, SPI0, PWM and SPI1. The PWM chip is the one that the
/// `pwm` overlay of the boot lines switches on, under the same label.
const PROCESSOR_DEVICES: [(u8, &str); 4] = [
    (3, "/dev/i2c-1"),
    (11, "/dev/spidev0.0"),
    (13, "pwm"),
    (21, "/dev/spidev1.0"),
];

fn read(path: &str) -> String {
    let path = Path::new(PACKAGE).join(path);
    std::fs::read_to_string(&path).unwrap_or_else(|error| panic!("{}: {error}", path.display()))
}

/// Everything a `BitBake` file sets or appends to `variable`, in file order.
fn assigned(file: &str, variable: &str) -> String {
    file.replace("\\\n", " ")
        .lines()
        .filter_map(|line| line.trim().strip_prefix(variable)?.split_once('"'))
        .filter(|(operator, _)| ["=", "+=", ".="].contains(&operator.trim()))
        .filter_map(|(_, value)| value.strip_suffix('"'))
        .collect()
}

/// The lines `BitBake` writes to `config.txt` for `RPI_EXTRA_CONFIG`.
fn boot_lines(configuration: &str) -> Vec<String> {
    assigned(configuration, "RPI_EXTRA_CONFIG")
        .split_terminator("\\n")
        .map(str::to_owned)
        .collect()
}

/// The lines of `config.txt` that give the backlight and the touch bus their pins.
fn device_lines([backlight, data, clock]: [u8; 3], touch_bus: &str) -> [String; 3] {
    let number = touch_bus.trim_start_matches("/dev/i2c-");
    [
        format!("dtoverlay=pwm,pin={backlight},func=4"),
        format!(
            "dtoverlay=i2c-gpio,bus={number},i2c_gpio_sda={data},i2c_gpio_scl={clock},\
             i2c_gpio_delay_us=6"
        ),
        format!("gpio={data},{clock}=pu"),
    ]
}

/// The settings of one `[section]` in a systemd or `NetworkManager` file.
fn section<'a>(file: &'a str, name: &str) -> Vec<&'a str> {
    file.lines()
        .skip_while(|line| *line != name)
        .skip(1)
        .take_while(|line| !line.starts_with('['))
        .collect()
}

/// The names of `required` that `present`, a list separated by spaces, lacks.
fn missing<'a>(required: &[&'a str], present: &str) -> Vec<&'a str> {
    let present: Vec<_> = present.split_whitespace().collect();
    required
        .iter()
        .copied()
        .filter(|name| !present.contains(name))
        .collect()
}

/// `file` without its one line that reads `line`.
fn without(file: &str, line: &str) -> String {
    let kept: Vec<_> = file.lines().filter(|other| other.trim() != line).collect();
    assert_eq!(kept.len() + 1, file.lines().count(), "lines with {line}");
    kept.join("\n")
}

/// Asserts that `variable` in the file at `path` lists every name of `required`,
/// and that taking any of them out would be noticed.
#[track_caller]
fn assert_lists(path: &str, variable: &str, required: &[&str]) {
    let file = read(path);
    assert_eq!(
        missing(required, &assigned(&file, variable)),
        [""; 0],
        "{variable} in {path}"
    );
    for name in required {
        let mutated = without(&file, &format!("{name} \\"));
        assert_eq!(missing(required, &assigned(&mutated, variable)), [*name]);
    }
}

#[track_caller]
fn assert_settings(path: &str, name: &str, required: &[&str]) {
    let file = read(path);
    let settings = section(&file, name);
    for setting in required {
        assert!(settings.contains(setting), "{path}: {name} lacks {setting}");
    }
}

#[test]
fn every_package_is_installed() {
    assert_lists(IMAGE, "IMAGE_INSTALL:append", &PACKAGES);
}

#[test]
fn every_driver_is_installed_and_loaded() {
    let packages = DRIVERS.map(|driver| format!("kernel-module-{driver}"));
    let packages = packages.each_ref().map(String::as_str);
    assert_lists(IMAGE, "IMAGE_INSTALL:append", &packages);
    assert_lists(CONFIGURATION, "KERNEL_MODULE_AUTOLOAD:rpi", &DRIVERS);
}

#[test]
fn a_kernel_without_a_built_in_driver_does_not_build() {
    assert_lists(KERNEL, "BUILT_IN_DRIVERS", &BUILT_IN_DRIVERS);
}

#[test]
fn every_overlay_is_shipped() {
    assert_lists(CONFIGURATION, "RPI_KERNEL_DEVICETREE_OVERLAYS", &OVERLAYS);
}

#[test]
fn every_overlay_of_the_boot_lines_is_required_here() {
    for line in BOOT_LINES {
        let Some(overlay) = line.strip_prefix("dtoverlay=") else {
            continue;
        };
        let name = overlay.split(',').next().unwrap_or_default();
        let file = format!("overlays/{name}.dtbo");
        assert!(name.is_empty() || OVERLAYS.contains(&&*file), "{file}");
    }
}

#[test]
fn the_boot_lines_are_complete_and_in_order() {
    assert_eq!(boot_lines(&read(CONFIGURATION)), BOOT_LINES);
}

#[test]
fn the_boot_lines_use_the_pins_and_the_touch_bus_of_the_firmware() {
    let BoardPins { display, touch, .. } = BoardPins::get();
    let pins = [
        display.backlight.gpio(),
        touch.data.gpio(),
        touch.clock.gpio(),
    ];
    let [backlight, data, clock] = pins.map(GPIO::bcm_number);
    let is_set = |line: &String| BOOT_LINES.contains(&&**line);
    for line in device_lines([backlight, data, clock], TOUCH_BUS) {
        assert!(is_set(&line), "{line}");
    }
    for changed in [
        device_lines([backlight - 1, data, clock], TOUCH_BUS),
        device_lines([backlight, clock, data], TOUCH_BUS),
        device_lines([backlight, data, clock], "/dev/i2c-6"),
    ] {
        assert!(!changed.iter().all(is_set), "{changed:?}");
    }
}

#[test]
fn every_device_is_the_one_behind_its_pins() {
    let pins = BoardPins::get();
    let devices = [
        (pins.sensors.clock.gpio(), SENSOR_BUS),
        (pins.display.clock.gpio(), DISPLAY_SPI),
        (pins.display.backlight.gpio(), BACKLIGHT_PWM_LABEL),
        (pins.leds.clock.gpio(), LED_SPI),
    ];
    assert_eq!(
        devices.map(|(line, device)| (line.bcm_number(), device)),
        PROCESSOR_DEVICES
    );
    assert_eq!(BACKLIGHT_PWM_CHANNEL, 1, "GPIO 13 is the second PWM output");
}

/// The kernel gives these paths. With another one no line opens, the backlight stays dark, and
/// a weak supply counts as a good one.
#[test]
fn the_lines_the_backlight_and_the_supply_monitor_are_where_the_kernel_puts_them() {
    assert_eq!(
        [GPIO_CHIP, PWM_CLASS, DEVICE_TREE, HWMON_CLASS],
        [
            "/dev/gpiochip0",
            "/sys/class/pwm",
            "/proc/device-tree",
            "/sys/class/hwmon"
        ]
    );
}

#[test]
fn a_missing_or_moved_boot_line_is_detected() {
    let first = "RPI_EXTRA_CONFIG .= \"dtoverlay=spi0-1cs\\n\"";
    let second = "RPI_EXTRA_CONFIG .= \"dtoverlay=spi1-1cs\\n\"";
    let configuration = read(CONFIGURATION);
    assert_ne!(boot_lines(&without(&configuration, first)), BOOT_LINES);

    let moved = configuration
        .replace(first, "")
        .replace(second, &format!("{second}\n{first}"));
    let mut lines = boot_lines(&moved);
    assert_ne!(lines, BOOT_LINES);
    lines.sort();
    let mut expected = BOOT_LINES;
    expected.sort_unstable();
    assert_eq!(lines, expected, "only the order differs");
}

#[test]
fn one_image_fits_every_supported_pi() {
    let configuration = read(CONFIGURATION);
    assert!(configuration.contains("\nmachine: raspberrypi-armv8\n"));
    assert!(read("justfile").contains("\nmachine := \"raspberrypi-armv8\"\n"));
    for (variable, value) in [
        ("DEFAULTTUNE", "cortexa53-nocrypto"),
        ("ENABLE_I2C", "1"),
        ("ENABLE_SPI_BUS", "1"),
        ("ENABLE_UART", "1"),
        ("VC4DTBO", "vc4-kms-v3d"),
        ("LICENSE_FLAGS_ACCEPTED", "synaptics-killswitch"),
    ] {
        assert_eq!(assigned(&configuration, variable), value, "{variable}");
    }
}

#[test]
fn network_manager_is_the_only_network_service() {
    let dnsmasq = read("yocto/meta-firmware/recipes-support/dnsmasq/dnsmasq_%.bbappend");
    assert_eq!(assigned(&dnsmasq, "SYSTEMD_AUTO_ENABLE"), "disable");
    let systemd = read("yocto/meta-firmware/recipes-core/systemd/systemd-conf_%.bbappend");
    assert_eq!(assigned(&systemd, "PACKAGECONFIG:remove"), "dhcp-ethernet");
}

#[test]
fn the_firmware_is_always_restarted() {
    assert_settings(SERVICE, "[Unit]", &["StartLimitIntervalSec=0"]);
    assert_settings(
        SERVICE,
        "[Service]",
        &["Type=notify", "WatchdogSec=15", "Restart=always"],
    );
    assert_settings(SERVICE, "[Install]", &["WantedBy=multi-user.target"]);
    let watchdog = format!("{SYSTEM_SETTINGS}/watchdog.conf");
    assert_settings(&watchdog, "[Manager]", &["RuntimeWatchdogSec=15"]);
}

/// The image has no login, so its journal cannot be read on the board.
#[test]
fn the_log_of_the_firmware_reaches_the_serial_console() {
    assert_settings(SERVICE, "[Service]", &["StandardError=journal+console"]);
}

#[test]
fn a_power_cut_finds_only_the_data_partition_open() {
    let image = read(IMAGE);
    assert_eq!(assigned(&image, "IMAGE_FEATURES"), "read-only-rootfs");
    assert_eq!(assigned(&image, "WKS_FILE"), "firmware.wks");

    let partitions = read(PARTITIONS);
    let partition = |mount: &str| {
        partitions
            .lines()
            .find_map(|line| line.strip_prefix(&format!("part {mount} ")))
            .unwrap_or_else(|| panic!("{PARTITIONS} has no {mount}"))
    };
    assert_eq!(
        missing(&["--fstype=vfat", "\"ro,nofail\""], partition("/boot")),
        [""; 0]
    );
    assert_eq!(missing(&["--fstype=ext4"], partition("/")), [""; 0]);
    for option in [
        "--fstype=ext4",
        "--fixed-size 256",
        "--fsoptions \"noatime,nodev,noexec,nosuid,nofail\"",
        "--fspassno 2",
    ] {
        assert!(partition("/var/lib").contains(option), "{option}");
    }
    let kernel = read("yocto/meta-firmware/recipes-bsp/bootfiles/rpi-cmdline.bbappend");
    assert_eq!(assigned(&kernel, "CMDLINE:append"), " fsck.repair=yes");
}

#[test]
fn saved_state_is_on_the_data_partition_and_logs_are_in_memory() {
    let settings = |name: &str| format!("{SYSTEM_SETTINGS}/{name}");
    assert_settings(
        &settings("networkmanager.conf"),
        "[keyfile]",
        &["path=/var/lib/NetworkManager/system-connections"],
    );
    assert_settings(
        &settings("journald.conf"),
        "[Journal]",
        &["Storage=volatile"],
    );
    let directories =
        read("yocto/meta-firmware/recipes-firmware/firmware/files/state-directory.conf");
    assert!(directories.contains("\nd /var/lib/firmware 0700 root root -\n"));
}

#[test]
fn an_unusable_data_partition_does_not_stop_other_services() {
    let fallback = format!("{SYSTEM_SETTINGS}/data-partition.conf");
    assert_settings(&fallback, "[Unit]", &["After=var-lib.mount"]);
    // Without this, the clock is never set and every download fails.
    assert_settings(
        &fallback,
        "[Service]",
        &["ExecStartPost=systemctl --no-block start default.target"],
    );
}

/// A settings file in any other folder is ignored without a message.
#[test]
fn every_system_setting_is_installed_where_it_is_read() {
    let recipe = read(SYSTEM_RECIPE);
    for (file, folder) in [
        (
            "data-partition.conf",
            "${systemd_system_unitdir}/var-volatile-lib.service.d",
        ),
        ("journald.conf", "${systemd_unitdir}/journald.conf.d"),
        (
            "networkmanager.conf",
            "${nonarch_libdir}/NetworkManager/conf.d",
        ),
        ("watchdog.conf", "${systemd_unitdir}/system.conf.d"),
    ] {
        let installed = format!("install -D -m 0644 \"${{S}}/{file}\" \"${{D}}{folder}/");
        assert!(recipe.contains(&installed), "{file} in {folder}");
    }
}

#[test]
fn text_outside_the_named_variable_or_section_does_not_count() {
    let file =
        "# NAMES = \"a\"\nNAMES = \"b \\\n    c \\\n\"\nNAMES:append = \" d\"\nNAMES += \"e\"\n";
    assert_eq!(
        missing(&["a", "b", "c", "d", "e"], &assigned(file, "NAMES")),
        ["a", "d"]
    );
    let file = "Early=1\n[Unit]\n#Off=1\nOn=1\n[Service]\nLate=1\n";
    assert_eq!(section(file, "[Unit]"), ["#Off=1", "On=1"]);
    assert_eq!(section(file, "[Install]"), [""; 0]);
}
