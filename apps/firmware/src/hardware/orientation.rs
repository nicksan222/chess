//! Which player the screen faces.

/// The way round the screen is read. The panel turns the picture and the touch
/// driver turns its coordinates, so a drawn position and a touched one always
/// mean the same place.
#[derive(Clone, Copy, Debug, Default, Eq, Hash, PartialEq)]
pub enum Orientation {
    /// Upright for the player sitting at rank 1.
    #[default]
    FacingWhite,
    /// Upright for the player sitting at rank 8.
    FacingBlack,
}

impl Orientation {
    /// The other player's view.
    #[must_use]
    pub const fn turned(self) -> Self {
        match self {
            Self::FacingWhite => Self::FacingBlack,
            Self::FacingBlack => Self::FacingWhite,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::Orientation;

    #[test]
    fn turning_twice_returns_to_the_same_player() {
        for orientation in [Orientation::FacingWhite, Orientation::FacingBlack] {
            assert_ne!(orientation.turned(), orientation);
            assert_eq!(orientation.turned().turned(), orientation);
        }
    }
}
