//! A screen's content as plain values, ready to be compared and drawn.

use super::{ROW_COUNT, Target, UiEvent};

/// The row of a message that cancels it.
pub(super) const CANCEL_ROW: usize = ROW_COUNT - 1;

/// Everything the screen shows.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct View {
    /// Name of the menu or operation, in the status bar.
    pub title: &'static str,
    /// One line under the title.
    pub notice: Option<Notice>,
    pub body: Body,
    /// What the finger is holding down, drawn highlighted.
    pub pressed: Option<Target>,
}

/// A line of status under the title.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Notice {
    Information(String),
    /// Something the player should act on.
    Warning(String),
}

/// What fills the screen below the status bar.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Body {
    /// Up to [`ROW_COUNT`] rows; `back` offers the way to the menu above.
    Menu { back: bool, rows: Vec<Row> },
    /// A message that holds the screen, with a cancel row when it can be ended.
    Message {
        lines: Vec<&'static str>,
        cancel: bool,
    },
}

/// One line of a menu.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Row {
    pub label: &'static str,
    pub detail: Detail,
}

/// What stands at the right end of a row.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Detail {
    Nothing,
    /// Tapping the row opens another menu.
    Submenu,
    /// The present value of a setting.
    Value(&'static str),
}

impl View {
    /// Whether the screen offers the way to the menu above.
    pub(super) const fn has_back(&self) -> bool {
        matches!(self.body, Body::Menu { back: true, .. })
    }

    /// What tapping `target` does on this screen; `None` where nothing is drawn.
    pub fn event(&self, target: Target) -> Option<UiEvent> {
        match (&self.body, target) {
            (Body::Menu { rows, .. }, Target::Row(index)) if index < rows.len() => {
                Some(UiEvent::Tapped(index))
            }
            (Body::Menu { back: true, .. }, Target::Back)
            | (Body::Message { cancel: true, .. }, Target::Row(CANCEL_ROW)) => Some(UiEvent::Back),
            _ => None,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn view(body: Body) -> View {
        View {
            title: "Test",
            notice: None,
            body,
            pressed: None,
        }
    }

    fn targets() -> impl Iterator<Item = Target> {
        (0..ROW_COUNT).map(Target::Row).chain([Target::Back])
    }

    #[test]
    fn a_menu_reacts_on_its_rows_and_on_back_when_it_has_a_parent() {
        let row = Row {
            label: "Row",
            detail: Detail::Nothing,
        };
        for back in [false, true] {
            let menu = view(Body::Menu {
                back,
                rows: vec![row, row],
            });
            let events: Vec<_> = targets().map(|target| menu.event(target)).collect();
            let mut expected = vec![Some(UiEvent::Tapped(0)), Some(UiEvent::Tapped(1))];
            expected.extend([None; 4]);
            expected.push(back.then_some(UiEvent::Back));
            assert_eq!(events, expected);
        }
    }

    #[test]
    fn a_message_reacts_only_on_its_cancel_row() {
        for cancel in [false, true] {
            let message = view(Body::Message {
                lines: vec!["Wait"],
                cancel,
            });
            for target in targets() {
                let expected = cancel && target == Target::Row(5);
                assert_eq!(
                    message.event(target),
                    expected.then_some(UiEvent::Back),
                    "{target:?}"
                );
            }
        }
    }
}
