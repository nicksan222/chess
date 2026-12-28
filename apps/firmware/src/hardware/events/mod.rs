//! Values reported by the physical hardware adapters.
//!
//! These events describe touches, piece presence and the state of the board without
//! exposing the GPIO, I2C, or sensing technology used to observe them. Game rules
//! and chess-piece identity belong outside the hardware layer.

mod piece;

use super::{health::Health, supply::Supply, touch::Touch};
use crate::events::{Bus, Subscription};

pub use piece::PieceEvent;

/// An observation emitted by an input hardware adapter.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HardwareEvent {
    /// What touches the screen now; `None` when nothing does.
    Touch(Option<Touch>),
    Piece(PieceEvent),
    /// Whether every square can be read.
    Sensors(Health),
    Supply(Supply),
}

/// Shared bus carrying every physical input observation.
pub type HardwareEventBus = Bus<HardwareEvent>;
/// Independent subscription to physical input observations.
pub type HardwareEventSubscription = Subscription<HardwareEvent>;

impl From<Option<Touch>> for HardwareEvent {
    fn from(touch: Option<Touch>) -> Self {
        Self::Touch(touch)
    }
}

impl From<PieceEvent> for HardwareEvent {
    fn from(event: PieceEvent) -> Self {
        Self::Piece(event)
    }
}

impl From<Supply> for HardwareEvent {
    fn from(supply: Supply) -> Self {
        Self::Supply(supply)
    }
}

#[cfg(test)]
mod tests {
    use embedded_graphics::geometry::Point;

    use super::*;

    #[test]
    fn every_observation_converts_to_its_hardware_event() {
        for touch in [
            None,
            Some(Touch::Unclear),
            Some(Touch::Finger(Point::new(3, 4))),
        ] {
            assert_eq!(HardwareEvent::from(touch), HardwareEvent::Touch(touch));
        }
        for supply in [Supply::Good, Supply::Weak] {
            assert_eq!(HardwareEvent::from(supply), HardwareEvent::Supply(supply));
        }
    }
}
