//! What the screen shows and what a finger on it means.
//!
//! Everything here is generic over the product: `menu` turns the menu and the
//! module status into a [`View`], and this module draws views, finds what a
//! finger touches and keeps the panel showing the latest one.

mod gesture;
mod layout;
mod render;
mod screen;
mod text;
mod view;

pub use gesture::Gestures;
pub use layout::{ROW_COUNT, Target, target_at};
#[cfg(test)]
pub(crate) use render::clipped;
pub use render::draw;
pub use screen::{Presentation, Screen};
pub use text::{Font, fits};
pub use view::{Body, Detail, Notice, Row, View};

/// What the player asked for by touching the screen.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum UiEvent {
    /// The row with this index, counted from the top.
    Tapped(usize),
    /// The back area, or the cancel row of a message.
    Back,
}
