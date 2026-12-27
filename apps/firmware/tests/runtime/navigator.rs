//! Drives the production menu by intent: tests name a `Request`, and the taps
//! that reach it are derived from the product menu definition.

use embedded_graphics::geometry::Point;
use firmware::{
    hardware::orientation::Orientation, harness::FirmwareHarness, menu::MAIN_MENU,
    modules::Request, runtime::Snapshot,
};
use menu::{Menu, MenuItem};

// Points are where the player sees them, so they stay the same when the screen
// is turned.

/// The middle of the back area.
pub(crate) const BACK: Point = Point::new(36, 36);
/// The middle of the row that cancels a blocking operation.
pub(crate) const CANCEL: Point = row(5);

/// More levels than the menu has.
const MOST_LEVELS: usize = 8;

/// The middle of the row with this index: rows are 64 pixels high, 68 apart, and
/// the first one starts at 76.
pub(crate) const fn row(index: u8) -> Point {
    Point::new(160, 108 + 68 * index as i32)
}

pub(crate) struct Navigator {
    pub firmware: FirmwareHarness,
}

impl Navigator {
    pub(crate) fn start() -> Self {
        Self::new(FirmwareHarness::start().unwrap())
    }

    pub(crate) fn new(firmware: FirmwareHarness) -> Self {
        Self { firmware }
    }

    /// Taps what the player sees at `point`.
    pub(crate) async fn tap(&mut self, point: Point) -> Snapshot {
        let on_the_glass = match self.firmware.snapshot().presentation().orientation {
            Orientation::FacingWhite => point,
            Orientation::FacingBlack => Point::new(319, 479) - point,
        };
        self.firmware.tap(on_the_glass).await.unwrap()
    }

    /// Returns to the main menu, then activates `request`.
    pub(crate) async fn open(&mut self, request: Request) -> Snapshot {
        let path = path_to(&MAIN_MENU, request)
            .unwrap_or_else(|| panic!("{request:?} is not reachable from the main menu"));
        // Bounded, so a stuck menu fails the test instead of hanging it.
        for _ in 0..MOST_LEVELS {
            if self.title() == MAIN_MENU.title() {
                break;
            }
            self.tap(BACK).await;
        }
        assert_eq!(self.title(), MAIN_MENU.title(), "back did not lead home");
        for index in path {
            self.tap(row(u8::try_from(index).unwrap())).await;
        }
        self.firmware.snapshot()
    }

    pub(crate) fn title(&self) -> &'static str {
        self.firmware.snapshot().view.title
    }
}

/// Every request the product menu exposes, in menu order.
pub(crate) fn every_request() -> Vec<Request> {
    let mut found = Vec::new();
    collect(&MAIN_MENU, &mut found);
    found
}

fn collect(menu: &Menu<'static, Request>, found: &mut Vec<Request>) {
    for item in menu.items() {
        match (item.as_action(), item.as_submenu()) {
            (Some(request), _) => found.push(*request),
            (_, Some(submenu)) => collect(submenu, found),
            _ => {}
        }
    }
}

/// Item indices from the root to the leaf that requests `request`.
fn path_to(menu: &Menu<'static, Request>, request: Request) -> Option<Vec<usize>> {
    menu.items().iter().enumerate().find_map(|(index, item)| {
        let rest = leaf_path(item, request)?;
        Some([vec![index], rest].concat())
    })
}

fn leaf_path(item: &MenuItem<'static, Request>, request: Request) -> Option<Vec<usize>> {
    match (item.as_action(), item.as_submenu()) {
        (Some(found), _) if *found == request => Some(Vec::new()),
        (_, Some(submenu)) => path_to(submenu, request),
        _ => None,
    }
}
