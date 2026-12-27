//! Where everything is on the screen. Drawing and hit-testing share it, so a
//! tap always lands on what is drawn there.

use embedded_graphics::{
    geometry::{Point, Size},
    primitives::Rectangle,
};

use crate::hardware::display::{HEIGHT, WIDTH};

/// Rows below the status bar.
pub const ROW_COUNT: usize = 6;

/// Height of the status bar. The rows and the gaps between them fill the rest.
const STATUS_HEIGHT: u32 = 72;
/// About 10 mm on this screen, the least a fingertip needs.
const ROW_HEIGHT: u32 = 64;
/// Untouchable space above each row, so a finger between two rows hits neither.
const ROW_GAP: u32 = 4;
/// Width of the back area at the left end of the status bar.
const BACK_WIDTH: u32 = 72;

const _: () = assert!(
    STATUS_HEIGHT as usize + (ROW_GAP + ROW_HEIGHT) as usize * ROW_COUNT == HEIGHT as usize,
    "the status bar and the rows fill the screen"
);

/// Something on the screen that reacts to a finger.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Target {
    Row(usize),
    Back,
}

pub(super) const fn status_bar() -> Rectangle {
    Rectangle::new(Point::zero(), Size::new(WIDTH as u32, STATUS_HEIGHT))
}

/// The square at the left end of the status bar.
pub(super) const fn back_area() -> Rectangle {
    Rectangle::new(Point::zero(), Size::new(BACK_WIDTH, STATUS_HEIGHT))
}

/// Everything below the status bar.
pub(super) fn body() -> Rectangle {
    Rectangle::with_corners(
        Point::new(0, pixels(STATUS_HEIGHT)),
        Point::new(i32::from(WIDTH) - 1, i32::from(HEIGHT) - 1),
    )
}

/// The row with this index, or `None` below the last one.
pub(super) fn row(index: usize) -> Option<Rectangle> {
    let above = u32::try_from(index).ok().filter(|_| index < ROW_COUNT)?;
    let top = STATUS_HEIGHT + ROW_GAP + above * (ROW_GAP + ROW_HEIGHT);
    Some(Rectangle::new(
        Point::new(0, pixels(top)),
        Size::new(u32::from(WIDTH), ROW_HEIGHT),
    ))
}

/// What a finger at `point` touches. The rest of the status bar and the gaps
/// between rows are nothing.
pub fn target_at(point: Point) -> Option<Target> {
    if back_area().contains(point) {
        return Some(Target::Back);
    }
    (0..ROW_COUNT)
        .find(|&index| row(index).is_some_and(|area| area.contains(point)))
        .map(Target::Row)
}

/// Screen distances are far below `i32::MAX`.
fn pixels(distance: u32) -> i32 {
    i32::try_from(distance).unwrap_or(i32::MAX)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn six_rows_end_exactly_at_the_bottom() {
        let tops: Vec<i32> = (0..ROW_COUNT)
            .map(|index| row(index).unwrap().top_left.y)
            .collect();
        assert_eq!(tops, [76, 144, 212, 280, 348, 416]);
        let last = row(ROW_COUNT - 1).unwrap();
        assert_eq!(last.bottom_right(), Some(Point::new(319, 479)));
        assert_eq!(row(ROW_COUNT), None);
    }

    #[test]
    fn a_row_reaches_from_its_first_to_its_last_pixel() {
        for index in 0..ROW_COUNT {
            let top = row(index).unwrap().top_left.y;
            for x in [0, 160, 319] {
                assert_eq!(target_at(Point::new(x, top - 1)), None, "gap above {index}");
                assert_eq!(target_at(Point::new(x, top)), Some(Target::Row(index)));
                assert_eq!(target_at(Point::new(x, top + 63)), Some(Target::Row(index)));
                assert_ne!(target_at(Point::new(x, top + 64)), Some(Target::Row(index)));
            }
        }
    }

    #[test]
    fn only_the_left_end_of_the_status_bar_reacts() {
        for point in [Point::zero(), Point::new(71, 71)] {
            assert_eq!(target_at(point), Some(Target::Back));
        }
        for point in [Point::new(72, 0), Point::new(319, 71), Point::new(0, 72)] {
            assert_eq!(target_at(point), None, "{point}");
        }
    }

    #[test]
    fn nothing_reacts_off_the_screen() {
        for point in [
            Point::new(-1, 100),
            Point::new(320, 100),
            Point::new(10, 480),
            Point::new(10, -1),
        ] {
            assert_eq!(target_at(point), None, "{point}");
        }
    }
}
