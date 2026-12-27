/// A semantic input understood by the menu state.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Input {
    /// Move toward the first entry.
    Up,
    /// Move toward the last entry.
    Down,
    /// Move left.
    Left,
    /// Move right.
    Right,
    /// Confirm the selected entry.
    Ok,
    /// Cancel the current operation or return to the parent menu.
    Escape,
}
