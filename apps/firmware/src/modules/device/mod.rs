//! The device itself: how bright it is, which player its screen faces, and
//! switching it off.
//!
//! What the player sets is remembered across restarts. The module only decides;
//! `outputs` applies its [`Status`] to the screen and the LEDs.

mod brightness;
mod engine;
mod power;
mod preferences;
mod storage;

use std::path::PathBuf;

use ::menu::{Menu, MenuItem};

pub use brightness::Brightness;
pub(super) use engine::Engine;
pub use power::PowerControl;
pub use preferences::Preferences;

/// What the module may touch outside this process. The default touches nothing.
#[derive(Clone, Debug, Default)]
pub struct Settings {
    /// Database the player's settings are kept in; `None` forgets them at exit.
    pub storage: Option<PathBuf>,
    /// Who switches the system off.
    pub power: PowerControl,
}

/// What the player set, and whether the system is going down.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct Status {
    pub preferences: Preferences,
    pub power: Power,
}

/// How far a shutdown has come.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum Power {
    #[default]
    On,
    /// The system was asked to switch off and will stop this process.
    ShuttingDown,
    /// The system refused; everything keeps running.
    ShutdownFailed,
}

/// Requests from the Settings menu.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Request {
    /// Go to the next brightness; after the highest comes the lowest.
    ChangeBrightness,
    /// Make the screen face the other player.
    TurnScreen,
    /// Switch the system off. The menu asks for confirmation first.
    ShutDown,
}

/// Asks once more, because switching the device on again takes a while.
static CONFIRM_SHUTDOWN: Menu<'static, super::Request> = Menu::new(
    "Shut Down?",
    &[MenuItem::action(
        "Yes, Shut Down",
        super::Request::Device(Request::ShutDown),
    )],
);

/// Device settings.
pub static MENU: Menu<'static, super::Request> = Menu::new(
    "Settings",
    &[
        MenuItem::action(
            "Brightness",
            super::Request::Device(Request::ChangeBrightness),
        ),
        MenuItem::action("Turn Screen", super::Request::Device(Request::TurnScreen)),
        MenuItem::submenu("Shut Down", &CONFIRM_SHUTDOWN),
    ],
);

/// The device module's facade; it offers other modules no operations.
#[derive(Clone, Copy, Debug)]
pub struct Device;
