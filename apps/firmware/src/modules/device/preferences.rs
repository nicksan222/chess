use persistence::{KeyValueStore, RetrieveError, SaveError, ValueDecodeError, ValueEncodeError};
use persistence::{persistence_schema, retrieve, save};

use super::Brightness;
use crate::hardware::orientation::Orientation;

/// What the player set, remembered across restarts.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct Preferences {
    pub brightness: Brightness,
    pub orientation: Orientation,
}

persistence_schema! {
    /// The stored form of [`Preferences`]. Keys and values must keep their
    /// meaning, because devices in use have them on their card.
    struct Stored {
        /// 0 is low, 1 is medium, 2 is high.
        brightness: u8 = b"device/brightness",
        facing_black: bool = b"device/facing-black",
    }
}

impl Preferences {
    /// Reads what was saved. A value that is absent or unknown to this version
    /// has its default.
    pub(super) fn load<S: KeyValueStore>(
        store: &mut S,
    ) -> Result<Self, RetrieveError<S::Error, ValueDecodeError>> {
        let brightness = match retrieve!(store, Stored::new().brightness)? {
            Some(0) => Brightness::Low,
            Some(1) => Brightness::Medium,
            Some(2) => Brightness::High,
            _ => Brightness::default(),
        };
        let orientation = match retrieve!(store, Stored::new().facing_black)? {
            Some(true) => Orientation::FacingBlack,
            Some(false) => Orientation::FacingWhite,
            None => Orientation::default(),
        };
        Ok(Self {
            brightness,
            orientation,
        })
    }

    pub(super) fn save<S: KeyValueStore>(
        self,
        store: &mut S,
    ) -> Result<(), SaveError<S::Error, ValueEncodeError>> {
        let brightness: u8 = match self.brightness {
            Brightness::Low => 0,
            Brightness::Medium => 1,
            Brightness::High => 2,
        };
        save!(store, Stored::new().brightness, brightness)?;
        let facing_black = self.orientation == Orientation::FacingBlack;
        save!(store, Stored::new().facing_black, facing_black)
    }
}

#[cfg(test)]
mod tests {
    use persistence::implementations::SqliteStore;

    use super::*;

    #[test]
    fn every_combination_survives_saving_and_loading() {
        let mut store = SqliteStore::in_memory().unwrap();
        for brightness in [Brightness::Low, Brightness::Medium, Brightness::High] {
            for orientation in [Orientation::FacingWhite, Orientation::FacingBlack] {
                let preferences = Preferences {
                    brightness,
                    orientation,
                };
                preferences.save(&mut store).unwrap();
                assert_eq!(Preferences::load(&mut store).unwrap(), preferences);
            }
        }
    }

    #[test]
    fn an_empty_store_or_an_unknown_value_gives_the_defaults() {
        let mut store = SqliteStore::in_memory().unwrap();
        assert_eq!(
            Preferences::load(&mut store).unwrap(),
            Preferences::default()
        );
        store.store(b"device/brightness", &[9]).unwrap();
        store.store(b"device/facing-black", &[1]).unwrap();
        assert_eq!(
            Preferences::load(&mut store).unwrap(),
            Preferences {
                brightness: Brightness::default(),
                orientation: Orientation::FacingBlack,
            }
        );
    }

    #[test]
    fn a_damaged_value_is_an_error() {
        let mut store = SqliteStore::in_memory().unwrap();
        store.store(b"device/brightness", &[1, 2, 3]).unwrap();
        assert!(Preferences::load(&mut store).is_err());
    }
}
