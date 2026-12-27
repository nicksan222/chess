//! The screen's backlight, dimmed by one of the Pi's PWM channels.

use std::{
    fs, io,
    path::{Path, PathBuf},
};

/// Fast enough that the eye does not see the light switch on and off.
const PERIOD_NS: u64 = 1_000_000;

/// A light that can be dimmed.
pub trait Backlight {
    /// Sets the light to `percent` of full; 0 is off and above 100 is full.
    ///
    /// # Errors
    ///
    /// Returns an error when the light cannot be controlled.
    fn set(&mut self, percent: u8) -> io::Result<()>;
}

/// A channel of the kernel's PWM class. Every change looks the channel up again,
/// so it works as soon as the kernel offers it.
#[derive(Debug)]
pub struct PwmBacklight {
    class: PathBuf,
    device: &'static str,
    channel: u8,
}

impl PwmBacklight {
    /// Names a channel without any I/O: `class` is `/sys/class/pwm`, and
    /// `device` is how the chip's device name ends. Chips are numbered in the
    /// order they are found, so a number would not name the same chip on every
    /// Pi model.
    pub fn new(class: impl Into<PathBuf>, device: &'static str, channel: u8) -> Self {
        Self {
            class: class.into(),
            device,
            channel,
        }
    }

    fn chip(&self) -> io::Result<PathBuf> {
        for entry in fs::read_dir(&self.class)? {
            let chip = entry?.path();
            let device = fs::canonicalize(chip.join("device"));
            let matches = device.is_ok_and(|device| {
                device
                    .file_name()
                    .is_some_and(|name| name.to_string_lossy().ends_with(self.device))
            });
            if matches {
                return Ok(chip);
            }
        }
        Err(io::Error::new(
            io::ErrorKind::NotFound,
            format!(
                "no PWM chip *{} in {}; the screen has no backlight",
                self.device,
                self.class.display()
            ),
        ))
    }

    fn exported(&self) -> io::Result<PathBuf> {
        let chip = self.chip()?;
        let channel = chip.join(format!("pwm{}", self.channel));
        if !channel.exists() {
            write(&chip.join("export"), self.channel)?;
        }
        Ok(channel)
    }
}

impl Backlight for PwmBacklight {
    fn set(&mut self, percent: u8) -> io::Result<()> {
        let channel = self.exported()?;
        let duty = PERIOD_NS * u64::from(percent.min(100)) / 100;
        // The period comes first: the kernel refuses a duty cycle beyond it.
        write(&channel.join("period"), PERIOD_NS)?;
        write(&channel.join("duty_cycle"), duty)?;
        write(&channel.join("enable"), u8::from(duty > 0))
    }
}

fn write(path: &Path, value: impl std::fmt::Display) -> io::Result<()> {
    fs::write(path, value.to_string())
        .map_err(|error| io::Error::new(error.kind(), format!("{}: {error}", path.display())))
}

#[cfg(test)]
mod tests {
    use std::os::unix::fs::symlink;

    use super::*;
    use crate::testing::TempDir;

    const DEVICE: &str = "20c000.pwm";

    /// Two PWM chips as on a Pi 4B, where the wanted one is not the first.
    fn class() -> TempDir {
        let class = TempDir::new();
        for (chip, device) in [("pwmchip0", "fe20c800.pwm"), ("pwmchip1", "fe20c000.pwm")] {
            class.write(&format!("devices/{device}/driver"), "");
            class.write(&format!("class/{chip}/export"), "");
            symlink(
                class.path().join("devices").join(device),
                class.path().join("class").join(chip).join("device"),
            )
            .unwrap();
        }
        class
    }

    fn backlight(class: &TempDir) -> PwmBacklight {
        PwmBacklight::new(class.path().join("class"), DEVICE, 1)
    }

    fn setting(class: &TempDir, name: &str) -> String {
        class.read(&format!("class/pwmchip1/pwm1/{name}"))
    }

    #[test]
    fn the_light_is_dimmed_on_the_chip_with_the_right_device() {
        let class = class();
        fs::create_dir(class.path().join("class/pwmchip1/pwm1")).unwrap();
        let mut light = backlight(&class);
        for (percent, duty, enable) in [
            (100, "1000000", "1"),
            (25, "250000", "1"),
            (0, "0", "0"),
            (200, "1000000", "1"),
        ] {
            light.set(percent).unwrap();
            assert_eq!(setting(&class, "period"), "1000000");
            assert_eq!(setting(&class, "duty_cycle"), duty, "{percent} percent");
            assert_eq!(setting(&class, "enable"), enable, "{percent} percent");
        }
        assert!(!class.path().join("class/pwmchip0/pwm1").exists());
        // The kernel refuses to export a channel twice.
        assert_eq!(class.read("class/pwmchip1/export"), "");
    }

    #[test]
    fn a_channel_the_kernel_has_not_exported_yet_is_asked_for() {
        let class = class();
        // A plain directory does not create the channel the way the kernel does.
        assert!(backlight(&class).set(50).is_err());
        assert_eq!(class.read("class/pwmchip1/export"), "1");
    }

    #[test]
    fn a_missing_chip_is_named() {
        let class = TempDir::new();
        class.write("class/README", "");
        let error = backlight(&class).set(50).unwrap_err();
        assert!(error.to_string().starts_with("no PWM chip *20c000.pwm in "));
        let mut nowhere = PwmBacklight::new("/no/such/class", DEVICE, 1);
        assert_eq!(nowhere.set(1).unwrap_err().kind(), io::ErrorKind::NotFound);
    }
}
