//! Thin adapters over the board's physical interfaces.

pub mod backlight;
pub mod button_panel;
mod buttons;
mod debounce;
pub mod display;
pub mod events;
pub mod hall;
#[cfg(target_os = "linux")]
pub mod linux_gpio;
#[cfg(target_os = "linux")]
pub mod linux_i2c;
#[cfg(target_os = "linux")]
pub mod linux_spi;
pub mod orientation;
pub mod pins;
pub mod spi;

pub use events::{HardwareEvent, HardwareEventBus, HardwareEventSubscription, PieceEvent};
