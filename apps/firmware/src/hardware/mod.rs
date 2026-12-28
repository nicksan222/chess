//! Thin adapters over the board's physical interfaces.

pub mod backlight;
pub mod backoff;
pub mod display;
pub mod events;
pub mod hall;
pub mod health;
pub mod leds;
#[cfg(target_os = "linux")]
pub mod linux_gpio;
#[cfg(target_os = "linux")]
pub mod linux_i2c;
#[cfg(target_os = "linux")]
pub mod linux_spi;
pub mod orientation;
pub mod pins;
pub mod spi;
pub mod supply;
pub mod touch;

pub use events::{HardwareEvent, HardwareEventBus, HardwareEventSubscription, PieceEvent};
