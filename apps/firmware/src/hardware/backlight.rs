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
    device_tree: PathBuf,
    label: &'static str,
    channel: u8,
}

impl PwmBacklight {
    /// Names a channel without any I/O: `class` is `/sys/class/pwm`, and `label`
    /// is what `device_tree`, `/proc/device-tree`, calls the chip. A Pi can have
    /// two chips. The kernel numbers them in the order it finds them, and their
    /// addresses differ between the models. The label always means the chip that
    /// the `pwm` overlay in `config.txt` switches on, because the boot firmware
    /// finds it by the same label.
    pub fn new(
        class: impl Into<PathBuf>,
        device_tree: impl Into<PathBuf>,
        label: &'static str,
        channel: u8,
    ) -> Self {
        Self {
            class: class.into(),
            device_tree: device_tree.into(),
            label,
            channel,
        }
    }

    /// The labelled chip's folder in the device tree. The file of a label holds
    /// the path below the root of the tree, and ends with a zero byte.
    fn node(&self) -> io::Result<PathBuf> {
        let symbol = self.device_tree.join("__symbols__").join(self.label);
        let path = fs::read_to_string(&symbol).map_err(|error| named(&symbol, &error))?;
        let node = self.device_tree.join(path.trim_matches(['/', '\0']));
        fs::canonicalize(&node).map_err(|error| named(&node, &error))
    }

    fn chip(&self) -> io::Result<PathBuf> {
        let node = self.node()?;
        for entry in fs::read_dir(&self.class)? {
            let chip = entry?.path();
            if fs::canonicalize(chip.join("device/of_node")).is_ok_and(|found| found == node) {
                return Ok(chip);
            }
        }
        Err(io::Error::new(
            io::ErrorKind::NotFound,
            format!(
                "no PWM chip in {} is {}; the screen has no backlight",
                self.class.display(),
                node.display()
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
    fs::write(path, value.to_string()).map_err(|error| named(path, &error))
}

/// The error with the file it is about.
fn named(path: &Path, error: &io::Error) -> io::Error {
    io::Error::new(error.kind(), format!("{}: {error}", path.display()))
}

#[cfg(test)]
mod tests {
    use std::os::unix::fs::symlink;

    use super::*;
    use crate::testing::TempDir;

    /// The device tree nodes of a Pi's PWM chips, the wanted one first, from the
    /// kernel's `bcm283x.dtsi`, `bcm2711.dtsi` and `rp1.dtsi`.
    const MODELS: [(&str, &[&str]); 3] = [
        ("3B, 3B+, 3A+ and Zero 2 W", &["soc/pwm@7e20c000"]),
        ("4B", &["soc/pwm@7e20c000", "soc/pwm@7e20c800"]),
        (
            "5",
            &[
                "axi/pcie@1000120000/rp1/pwm@98000",
                "axi/pcie@1000120000/rp1/pwm@9c000",
            ],
        ),
    ];

    /// The folders of a Pi: its device tree, and its PWM chips in the order given.
    fn pi(wanted: &str, chips: &[&str]) -> TempDir {
        let pi = TempDir::new();
        pi.write("tree/__symbols__/pwm", &format!("/{wanted}\0"));
        pi.write(&format!("tree/{wanted}/status"), "okay\0");
        pi.write("class/README", "");
        for (number, node) in chips.iter().enumerate() {
            pi.write(&format!("tree/{node}/status"), "okay\0");
            pi.write(&format!("devices/{number}/driver"), "");
            pi.write(&format!("class/pwmchip{number}/export"), "");
            let link = |target: String, link: String| {
                symlink(pi.path().join(target), pi.path().join(link)).unwrap();
            };
            link(format!("tree/{node}"), format!("devices/{number}/of_node"));
            link(
                format!("devices/{number}"),
                format!("class/pwmchip{number}/device"),
            );
        }
        pi
    }

    /// A Pi 4B, whose wanted chip is the second one.
    fn pi_4b() -> TempDir {
        let nodes = MODELS[1].1;
        pi(nodes[0], &[nodes[1], nodes[0]])
    }

    fn backlight(pi: &TempDir) -> PwmBacklight {
        PwmBacklight::new(pi.path().join("class"), pi.path().join("tree"), "pwm", 1)
    }

    fn setting(pi: &TempDir, name: &str) -> String {
        pi.read(&format!("class/pwmchip1/pwm1/{name}"))
    }

    #[test]
    fn the_light_is_dimmed_on_the_chip_with_the_right_device() {
        let pi = pi_4b();
        fs::create_dir(pi.path().join("class/pwmchip1/pwm1")).unwrap();
        let mut light = backlight(&pi);
        for (percent, duty, enable) in [
            (100, "1000000", "1"),
            (25, "250000", "1"),
            (0, "0", "0"),
            (200, "1000000", "1"),
        ] {
            light.set(percent).unwrap();
            assert_eq!(setting(&pi, "period"), "1000000");
            assert_eq!(setting(&pi, "duty_cycle"), duty, "{percent} percent");
            assert_eq!(setting(&pi, "enable"), enable, "{percent} percent");
        }
        assert!(!pi.path().join("class/pwmchip0/pwm1").exists());
        // The kernel refuses to export a channel twice.
        assert_eq!(pi.read("class/pwmchip1/export"), "");
    }

    #[test]
    fn every_pi_model_finds_its_chip_whatever_its_number() {
        for (model, nodes) in MODELS {
            for number in 0..nodes.len() {
                let mut chips = nodes.to_vec();
                chips.rotate_right(number);
                let pi = pi(nodes[0], &chips);
                assert_eq!(
                    backlight(&pi).chip().unwrap(),
                    pi.path().join(format!("class/pwmchip{number}")),
                    "{model}"
                );
            }
        }
    }

    #[test]
    fn a_channel_the_kernel_has_not_exported_yet_is_asked_for() {
        let pi = pi_4b();
        // A plain directory does not create the channel the way the kernel does.
        assert!(backlight(&pi).set(50).is_err());
        assert_eq!(pi.read("class/pwmchip1/export"), "1");
    }

    /// The other chip of the Pi may be there: it drives another pin.
    #[test]
    fn a_missing_chip_is_named() {
        for (_, nodes) in MODELS {
            let pi = pi(nodes[0], &nodes[1..]);
            let error = backlight(&pi).set(50).unwrap_err();
            assert_eq!(error.kind(), io::ErrorKind::NotFound);
            let message = error.to_string();
            assert!(message.starts_with("no PWM chip in "), "{message}");
            assert!(message.contains(nodes[0]), "{message}");
        }
    }

    #[test]
    fn a_device_tree_without_the_label_or_the_chip_is_named() {
        let pi = pi_4b();
        fs::remove_dir_all(pi.path().join("tree/soc")).unwrap();
        let error = backlight(&pi).set(1).unwrap_err().to_string();
        assert!(error.contains("tree/soc/pwm@7e20c000: "), "{error}");
        fs::remove_file(pi.path().join("tree/__symbols__/pwm")).unwrap();
        let error = backlight(&pi).set(1).unwrap_err().to_string();
        assert!(error.contains("__symbols__/pwm: "), "{error}");
    }
}
