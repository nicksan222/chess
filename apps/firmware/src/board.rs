//! Names of the Linux devices and services this board's firmware depends on.
//! The image provides them; see the boot settings in `apps/firmware/yocto`.

/// GPIO character device exposing the Pi's BCM-numbered header lines.
pub const GPIO_CHIP: &str = "/dev/gpiochip0";

/// Consumer label the kernel shows for lines this process has requested.
pub const GPIO_CONSUMER: &str = "firmware";

/// I2C character device of the eight Hall banks.
pub const SENSOR_BUS: &str = "/dev/i2c-1";

/// I2C character device of the touch controller alone.
pub const TOUCH_BUS: &str = "/dev/i2c-7";

/// SPI character device of the screen.
pub const DISPLAY_SPI: &str = "/dev/spidev0.0";

/// SPI character device of the LED chain.
pub const LED_SPI: &str = "/dev/spidev1.0";

/// The kernel's list of PWM chips.
pub const PWM_CLASS: &str = "/sys/class/pwm";

/// The Pi's description of its own hardware, as the kernel shows it.
pub const DEVICE_TREE: &str = "/proc/device-tree";

/// What that description calls the PWM chip behind the backlight pin. The chip
/// itself is not the same on every supported Pi, and neither is its address.
pub const BACKLIGHT_PWM_LABEL: &str = "pwm";

/// The channel of that chip which drives the backlight pin.
pub const BACKLIGHT_PWM_CHANNEL: u8 = 1;

/// The kernel's list of voltage and temperature monitors.
pub const HWMON_CLASS: &str = "/sys/class/hwmon";

/// `NetworkManager`'s name for the board's Wi-Fi radio.
pub const WIFI_INTERFACE: &str = "wlan0";

/// Database of the player's settings, on the image's writable data area.
pub const SETTINGS_DATABASE: &str = "/var/lib/firmware/settings.sqlite3";
