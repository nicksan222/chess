//! What the board has reported about the parts that can fail while it runs.

use super::{HardwareEvent, supply::Supply, touch::Touch};

/// Whether a part does its work.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum Health {
    #[default]
    Working,
    Failed,
}

/// The latest report about each part. A part counts as working until it fails.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct BoardHealth {
    pub supply: Supply,
    pub touch: Health,
    pub sensors: Health,
}

impl BoardHealth {
    /// Notes what `event` says about the part it comes from.
    pub fn observe(&mut self, event: HardwareEvent) {
        match event {
            HardwareEvent::Touch(Some(Touch::Unreadable)) => self.touch = Health::Failed,
            HardwareEvent::Touch(_) => self.touch = Health::Working,
            HardwareEvent::Sensors(health) => self.sensors = health,
            HardwareEvent::Supply(supply) => self.supply = supply,
            HardwareEvent::Piece(_) => {}
        }
    }
}

#[cfg(test)]
mod tests {
    use chess::Square;
    use embedded_graphics::geometry::Point;

    use super::*;
    use crate::hardware::PieceEvent;

    const GOOD: BoardHealth = BoardHealth {
        supply: Supply::Good,
        touch: Health::Working,
        sensors: Health::Working,
    };

    #[test]
    fn each_report_changes_its_own_part_until_the_next_one() {
        let reports = [
            (
                HardwareEvent::Touch(Some(Touch::Unreadable)),
                BoardHealth {
                    touch: Health::Failed,
                    ..GOOD
                },
                HardwareEvent::Touch(None),
            ),
            (
                HardwareEvent::Sensors(Health::Failed),
                BoardHealth {
                    sensors: Health::Failed,
                    ..GOOD
                },
                HardwareEvent::Sensors(Health::Working),
            ),
            (
                HardwareEvent::Supply(Supply::Weak),
                BoardHealth {
                    supply: Supply::Weak,
                    ..GOOD
                },
                HardwareEvent::Supply(Supply::Good),
            ),
        ];
        let mut board = BoardHealth::default();
        assert_eq!(board, GOOD);
        for (failure, failed, recovery) in reports {
            board.observe(failure);
            assert_eq!(board, failed);
            board.observe(HardwareEvent::Piece(PieceEvent::Placed(Square::E4)));
            assert_eq!(board, failed);
            board.observe(recovery);
            assert_eq!(board, GOOD);
        }
    }

    #[test]
    fn a_touch_that_is_no_tap_is_not_a_failure() {
        let mut board = GOOD;
        for touch in [Touch::Unclear, Touch::Finger(Point::zero())] {
            board.observe(HardwareEvent::Touch(Some(touch)));
            assert_eq!(board, GOOD);
        }
    }
}
