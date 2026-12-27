//! Turns touches into taps: a finger that comes down and lifts on one target.

use super::{Target, UiEvent, View, target_at};
use crate::hardware::touch::Touch;

/// Follows one finger from the moment it comes down until nothing touches the
/// screen any more.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct Gestures {
    state: State,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
enum State {
    #[default]
    Untouched,
    Pressed {
        target: Target,
        event: UiEvent,
    },
    /// The finger moved away, another one joined, or it never was on anything.
    /// Nothing counts until the screen is untouched again.
    Cancelled,
}

impl Gestures {
    /// Takes the latest touch and returns the tap it completes, if any. `view`
    /// is what the screen shows while it is touched; a target that means
    /// something else by the time the finger lifts is not tapped.
    pub fn follow(&mut self, touch: Option<Touch>, view: &View) -> Option<UiEvent> {
        let event_of = |target| view.event(target).map(|event| (target, event));
        let Some(touch) = touch else {
            let State::Pressed { target, event } = std::mem::take(&mut self.state) else {
                return None;
            };
            return (view.event(target) == Some(event)).then_some(event);
        };
        let touched = match touch {
            Touch::Finger(point) => target_at(point).and_then(event_of),
            Touch::Unclear | Touch::Unreadable => None,
        };
        self.state = match (self.state, touched) {
            (State::Untouched, Some((target, event))) => State::Pressed { target, event },
            (State::Pressed { target, .. }, Some((now, _))) if now == target => self.state,
            _ => State::Cancelled,
        };
        None
    }

    /// The target the finger would activate by lifting now.
    pub const fn pressed(&self) -> Option<Target> {
        match self.state {
            State::Pressed { target, .. } => Some(target),
            State::Untouched | State::Cancelled => None,
        }
    }
}

#[cfg(test)]
mod tests {
    use embedded_graphics::geometry::Point;

    use super::*;
    use crate::ui::{Body, Detail, Row};

    const IN_ROW_1: Point = Point::new(100, 160);
    const BACK: Point = Point::new(20, 20);
    const GAP_BELOW_ROW_1: Point = Point::new(100, 209);

    fn menu() -> View {
        let row = Row {
            label: "Row",
            detail: Detail::Nothing,
        };
        View {
            title: "Test",
            notice: None,
            body: Body::Menu {
                back: true,
                rows: vec![row; 3],
            },
            pressed: None,
        }
    }

    fn message() -> View {
        View {
            body: Body::Message {
                lines: Vec::new(),
                cancel: true,
            },
            ..menu()
        }
    }

    const fn finger(point: Point) -> Touch {
        Touch::Finger(point)
    }

    /// Feeds the touches and then lifts the finger.
    fn tap(touches: &[Touch]) -> Option<UiEvent> {
        let view = menu();
        let mut gestures = Gestures::default();
        for &touch in touches {
            assert_eq!(
                gestures.follow(Some(touch), &view),
                None,
                "nothing happens yet"
            );
        }
        gestures.follow(None, &view)
    }

    #[test]
    fn a_finger_that_lifts_where_it_came_down_taps() {
        assert_eq!(tap(&[finger(IN_ROW_1)]), Some(UiEvent::Tapped(1)));
        assert_eq!(tap(&[finger(BACK)]), Some(UiEvent::Back));
        // It may move within the target.
        let edges = [Point::new(0, 144), Point::new(319, 207)].map(finger);
        assert_eq!(tap(&edges), Some(UiEvent::Tapped(1)));
    }

    #[test]
    fn leaving_the_target_cancels_even_when_the_finger_returns() {
        let elsewhere = [
            Point::new(100, 100),
            GAP_BELOW_ROW_1,
            Point::new(200, 20),
            BACK,
            Point::new(100, 460),
        ];
        for point in elsewhere {
            assert_eq!(tap(&[finger(IN_ROW_1), finger(point)]), None, "{point}");
            let returned = [IN_ROW_1, point, IN_ROW_1].map(finger);
            assert_eq!(tap(&returned), None, "{point} and back");
            let entered = [point, IN_ROW_1].map(finger);
            if point == GAP_BELOW_ROW_1 || point == Point::new(200, 20) {
                assert_eq!(tap(&entered), None, "sliding in from {point}");
            }
        }
    }

    #[test]
    fn a_second_finger_or_an_unreadable_panel_cancels() {
        for other in [Touch::Unclear, Touch::Unreadable] {
            assert_eq!(tap(&[finger(IN_ROW_1), other]), None);
            assert_eq!(tap(&[finger(IN_ROW_1), other, finger(IN_ROW_1)]), None);
            assert_eq!(tap(&[other, finger(IN_ROW_1)]), None);
        }
    }

    #[test]
    fn gaps_the_status_bar_and_empty_rows_do_nothing() {
        for point in [
            GAP_BELOW_ROW_1,
            Point::new(200, 20),
            Point::new(319, 0),
            // The fourth row; the menu has three.
            Point::new(100, 300),
        ] {
            assert_eq!(tap(&[finger(point)]), None, "{point}");
        }
    }

    #[test]
    fn the_next_tap_works_after_a_cancelled_one() {
        let view = menu();
        let mut gestures = Gestures::default();
        for touch in [Some(finger(IN_ROW_1)), Some(Touch::Unclear), None] {
            assert_eq!(gestures.follow(touch, &view), None);
        }
        gestures.follow(Some(finger(IN_ROW_1)), &view);
        assert_eq!(gestures.follow(None, &view), Some(UiEvent::Tapped(1)));
        assert_eq!(gestures.follow(None, &view), None, "a tap counts once");
    }

    #[test]
    fn a_target_that_changed_its_meaning_under_the_finger_is_not_tapped() {
        let cancel_row = finger(Point::new(100, 450));
        let mut six_rows = menu();
        if let Body::Menu { rows, .. } = &mut six_rows.body {
            rows.resize(
                6,
                Row {
                    label: "Row",
                    detail: Detail::Nothing,
                },
            );
        }
        for (before, after) in [(message(), menu()), (message(), six_rows)] {
            let mut gestures = Gestures::default();
            gestures.follow(Some(cancel_row), &before);
            assert_eq!(gestures.follow(None, &after), None);
        }
    }

    #[test]
    fn the_pressed_target_is_known_only_while_it_would_be_tapped() {
        let view = menu();
        let mut gestures = Gestures::default();
        assert_eq!(gestures.pressed(), None);
        gestures.follow(Some(finger(IN_ROW_1)), &view);
        assert_eq!(gestures.pressed(), Some(Target::Row(1)));
        gestures.follow(Some(finger(GAP_BELOW_ROW_1)), &view);
        assert_eq!(gestures.pressed(), None);
        gestures.follow(None, &view);
        gestures.follow(Some(finger(BACK)), &view);
        assert_eq!(gestures.pressed(), Some(Target::Back));
        gestures.follow(None, &view);
        assert_eq!(gestures.pressed(), None);
    }
}
