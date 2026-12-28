//! Values worth adjusting on a prototype without rebuilding the firmware.
//!
//! Each value has a built-in default and a `FIRMWARE_*` environment variable.
//! systemd reads overrides from `/etc/default/firmware`, which the image ships
//! with every variable commented out at its default (see [`env_file`]).
//! Adding a value is one line in the `tuning!` declaration below.

#[macro_use]
mod macros;
mod error;
mod template;

use logger::{info, warn};

pub use error::TuningError;
use error::parse;
pub use template::env_file;

tuning! {
    /// Hall-sensor scanning; see `docs/host.md#reading-the-board`.
    hall: HallTuning {
        /// Target period of one complete eight-bank scan.
        scan_interval: 25 ms in 5..=1000 from "FIRMWARE_HALL_SCAN_INTERVAL_MS";
        /// Consecutive complete scans that must agree before a piece change or a
        /// failure of the sensors is reported. The sensors themselves only sample
        /// every 27-75 ms.
        stable_scans: 2 scans in 1..=20 from "FIRMWARE_HALL_STABLE_SCANS";
    }
    /// The touch controller.
    touch: TouchTuning {
        /// How often the controller's interrupt line is looked at.
        poll_interval: 20 ms in 5..=100 from "FIRMWARE_TOUCH_POLL_INTERVAL_MS";
    }
    /// The LED under each square.
    leds: LedTuning {
        /// How often lit LEDs are sent their colours again and their power switch
        /// is asked for a fault.
        refresh_interval: 100 ms in 20..=1000 from "FIRMWARE_LED_REFRESH_INTERVAL_MS";
        /// Which colour each LED takes first, second and third: 0 is green, red,
        /// blue; 1 is blue, green, red; 2 is red, green, blue; 3 is red, blue,
        /// green; 4 is green, blue, red; 5 is blue, red, green.
        colour_order: 3 order in 0..=5 from "FIRMWARE_LED_COLOUR_ORDER";
    }
    /// Bringing back a screen, touch controller or LED chain that failed.
    recovery: RecoveryTuning {
        /// How often a working device is asked whether it still has its settings.
        /// The screen is also sent a tenth of its picture again each time.
        check_interval: 2000 ms in 500..=60_000 from "FIRMWARE_RECOVERY_CHECK_INTERVAL_MS";
        /// The wait before the first retry. It doubles after every failure in a row.
        retry_delay: 1000 ms in 100..=60_000 from "FIRMWARE_RECOVERY_RETRY_DELAY_MS";
        /// The longest wait between two retries.
        longest_retry_delay: 10_000 ms in 1000..=600_000 from "FIRMWARE_RECOVERY_LONGEST_RETRY_DELAY_MS";
    }
    /// The Pi's own low-voltage warning.
    supply: SupplyTuning {
        /// How often the warning is read.
        poll_interval: 1000 ms in 100..=60_000 from "FIRMWARE_SUPPLY_POLL_INTERVAL_MS";
        /// How long the warning must stay away before the supply counts as good
        /// again and the LEDs get their full current back.
        recovery_delay: 30_000 ms in 1000..=600_000 from "FIRMWARE_SUPPLY_RECOVERY_DELAY_MS";
    }
}

/// Every tuning variable shares this prefix; other names are not ours.
const PREFIX: &str = "FIRMWARE_";

/// One tunable value as it is written in the environment.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Variable {
    /// The environment variable, such as `FIRMWARE_HALL_SCAN_INTERVAL_MS`.
    pub name: &'static str,
    /// Documentation of the group the variable belongs to.
    pub group: &'static str,
    /// What the variable controls.
    pub doc: &'static str,
    /// The built-in value, in `unit`.
    pub default: u64,
    /// The smallest accepted value, in `unit`.
    pub min: u64,
    /// The largest accepted value, in `unit`.
    pub max: u64,
    /// The unit the value is written in, such as `ms`.
    pub unit: &'static str,
}

/// What reading one environment variable did.
#[derive(Debug, Eq, PartialEq)]
enum Applied {
    Overridden,
    Unknown,
    Unrelated,
}

impl Tuning {
    /// Reads overrides from the process environment.
    ///
    /// # Errors
    ///
    /// Returns [`TuningError`] for a `FIRMWARE_*` value that is not a number or is
    /// out of range.
    #[allow(
        clippy::disallowed_methods,
        reason = "tuning is the only reader of the process environment"
    )]
    pub fn from_env() -> Result<Self, TuningError> {
        Self::from_vars(std::env::vars_os().map(|(name, value)| {
            (
                name.to_string_lossy().into_owned(),
                value.to_string_lossy().into_owned(),
            )
        }))
    }

    /// Starts from [`Tuning::DEFAULT`] and applies every `FIRMWARE_*`
    /// variable, logging each override. An unknown `FIRMWARE_*` name, most
    /// likely a typo, is logged as a warning and ignored; a value that is not
    /// a number or is out of range is an error.
    ///
    /// # Errors
    ///
    /// Returns [`TuningError`] for a value that is not a number or is out of
    /// range.
    pub fn from_vars(
        vars: impl IntoIterator<Item = (String, String)>,
    ) -> Result<Self, TuningError> {
        let mut tuning = Self::DEFAULT;
        for (name, value) in vars {
            match tuning.apply(&name, &value)? {
                Applied::Overridden => info!("tuning override: {name}={value}"),
                Applied::Unknown => warn!("ignoring unknown tuning variable {name}"),
                Applied::Unrelated => {}
            }
        }
        Ok(tuning)
    }

    fn apply(&mut self, name: &str, value: &str) -> Result<Applied, TuningError> {
        if !name.starts_with(PREFIX) {
            return Ok(Applied::Unrelated);
        }
        Ok(if self.set(name, value)? {
            Applied::Overridden
        } else {
            Applied::Unknown
        })
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use super::*;
    use crate::hardware::leds::ColourOrder;

    fn vars(pairs: &[(&str, &str)]) -> Vec<(String, String)> {
        pairs
            .iter()
            .map(|&(name, value)| (name.to_owned(), value.to_owned()))
            .collect()
    }

    #[test]
    fn defaults_are_the_declared_values() {
        assert_eq!(Tuning::DEFAULT, Tuning::default());
        assert_eq!(
            Tuning::DEFAULT.hall,
            HallTuning {
                scan_interval: Duration::from_millis(25),
                stable_scans: 2,
            }
        );
        assert_eq!(Tuning::DEFAULT.leds.colour_order, ColourOrder::RedBlueGreen);
    }

    #[test]
    fn the_colour_order_is_chosen_by_its_number() {
        for (number, expected) in [
            ("0", ColourOrder::GreenRedBlue),
            ("1", ColourOrder::BlueGreenRed),
            ("2", ColourOrder::RedGreenBlue),
            ("3", ColourOrder::RedBlueGreen),
            ("4", ColourOrder::GreenBlueRed),
            ("5", ColourOrder::BlueRedGreen),
        ] {
            let tuning = Tuning::from_vars(vars(&[("FIRMWARE_LED_COLOUR_ORDER", number)])).unwrap();
            assert_eq!(tuning.leds.colour_order, expected);
        }
        assert!(Tuning::from_vars(vars(&[("FIRMWARE_LED_COLOUR_ORDER", "6")])).is_err());
    }

    #[test]
    fn defaults_lie_within_their_ranges_and_both_bounds_fit_the_field() {
        for variable in Tuning::VARIABLES {
            assert!(variable.name.starts_with(PREFIX), "{variable:?}");
            assert!(variable.min <= variable.max, "{variable:?}");
            assert!(
                (variable.min..=variable.max).contains(&variable.default),
                "{variable:?}"
            );
            for bound in [variable.min, variable.max, variable.default] {
                let mut tuning = Tuning::DEFAULT;
                assert_eq!(tuning.set(variable.name, &bound.to_string()), Ok(true));
            }
        }
    }

    #[test]
    fn variable_names_are_unique() {
        let mut names: Vec<_> = Tuning::VARIABLES.iter().map(|v| v.name).collect();
        names.sort_unstable();
        names.dedup();
        assert_eq!(names.len(), Tuning::VARIABLES.len());
    }

    #[test]
    fn no_variables_gives_the_defaults() {
        assert_eq!(Tuning::from_vars(Vec::new()), Ok(Tuning::DEFAULT));
    }

    #[test]
    fn overrides_replace_only_their_own_value() {
        let tuning = Tuning::from_vars(vars(&[
            ("PATH", "/usr/bin"),
            ("FIRMWARE_HALL_SCAN_INTERVAL_MS", " 45 "),
        ]))
        .unwrap();
        assert_eq!(tuning.hall.scan_interval, Duration::from_millis(45));
        assert_eq!(tuning.hall.stable_scans, HallTuning::DEFAULT.stable_scans);
        assert_eq!(tuning.touch, TouchTuning::DEFAULT);
    }

    #[test]
    fn a_value_that_is_not_a_number_is_rejected() {
        let error =
            Tuning::from_vars(vars(&[("FIRMWARE_HALL_SCAN_INTERVAL_MS", "20ms")])).unwrap_err();
        assert_eq!(
            error,
            TuningError::NotANumber {
                name: "FIRMWARE_HALL_SCAN_INTERVAL_MS",
                value: "20ms".to_owned(),
                range: 5..=1000,
                unit: "ms",
            }
        );
        assert_eq!(
            error.to_string(),
            r#"FIRMWARE_HALL_SCAN_INTERVAL_MS="20ms" is not a whole number; expected 5 to 1000 ms"#
        );
    }

    #[test]
    fn a_value_out_of_range_is_rejected() {
        for value in ["4", "101", "-5"] {
            let error =
                Tuning::from_vars(vars(&[("FIRMWARE_TOUCH_POLL_INTERVAL_MS", value)])).unwrap_err();
            assert!(
                error
                    .to_string()
                    .starts_with(&format!("FIRMWARE_TOUCH_POLL_INTERVAL_MS={value:?} ")),
                "{error}"
            );
            assert!(
                error.to_string().ends_with("expected 5 to 100 ms"),
                "{error}"
            );
        }
        assert_eq!(
            Tuning::from_vars(vars(&[("FIRMWARE_TOUCH_POLL_INTERVAL_MS", "101")]))
                .unwrap_err()
                .to_string(),
            r#"FIRMWARE_TOUCH_POLL_INTERVAL_MS="101" is out of range; expected 5 to 100 ms"#
        );
    }

    #[test]
    fn unknown_firmware_variables_are_reported_and_others_ignored() {
        let mut tuning = Tuning::DEFAULT;
        assert_eq!(
            tuning.apply("FIRMWARE_HALL_SCAN_INTERVAL", "30"),
            Ok(Applied::Unknown)
        );
        assert_eq!(tuning.apply("HOME", "/root"), Ok(Applied::Unrelated));
        assert_eq!(
            tuning.apply("FIRMWARE_HALL_SCAN_INTERVAL_MS", "30"),
            Ok(Applied::Overridden)
        );
        // A typo is a warning, not a startup failure.
        assert_eq!(
            Tuning::from_vars(vars(&[("FIRMWARE_HALL_SCAN_INTERVAL", "abc")])),
            Ok(Tuning::DEFAULT)
        );
    }

    /// The full `u8` range of the `scans` unit, beyond any range the firmware declares.
    mod scans {
        #![allow(
            unreachable_pub,
            reason = "the macro declares pub items inside a test-only module"
        )]

        use super::super::{TuningError, Variable, parse};

        tuning! {
            /// A test group.
            sensors: SensorTuning {
                /// Consecutive agreeing scans before a change counts.
                agree: 3 scans in 1..=255 from "FIRMWARE_TEST_AGREE_SCANS";
            }
        }

        #[test]
        fn scans_are_u8_counts() {
            let mut tuning = Tuning::DEFAULT;
            assert_eq!(tuning.sensors.agree, 3_u8);
            assert_eq!(tuning.set("FIRMWARE_TEST_AGREE_SCANS", "255"), Ok(true));
            assert_eq!(tuning.sensors.agree, u8::MAX);
            assert!(matches!(
                tuning.set("FIRMWARE_TEST_AGREE_SCANS", "256"),
                Err(TuningError::OutOfRange { .. })
            ));
            assert_eq!(Tuning::VARIABLES[0].unit, "scans");
            assert_eq!(Tuning::VARIABLES[0].group, SensorTuning::DOC);
        }
    }
}
