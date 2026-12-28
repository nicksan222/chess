use menu::{Event, Input, MAX_MENU_DEPTH, Menu, MenuItem, MenuState};

use crate::common::{Action, is_showing};

static NESTED: Menu<'static, Action> = Menu::new(
    "Nested",
    &[
        MenuItem::action("Help", Action::ShowHelp),
        MenuItem::blocking_action("Connect", Action::Start, Action::CancelStart),
    ],
);
static ROOT: Menu<'static, Action> = Menu::new(
    "Root",
    &[
        MenuItem::action("Wifi", Action::Wifi),
        MenuItem::submenu("Nested", &NESTED),
        MenuItem::action("Help", Action::ShowHelp),
    ],
);
static EMPTY: Menu<'static, Action> = Menu::new("Empty", &[]);
static TOWER: Menu<'static, Action> = Menu::new("Tower", &[MenuItem::submenu("Up", &TOWER)]);

#[test]
fn an_action_entry_is_selected_and_activated_in_one_step() {
    let mut state = MenuState::new(&ROOT);

    assert_eq!(state.activate_index(2), Event::Activated(&Action::ShowHelp));
    assert_eq!(state.selected_index(), 2);
    assert_eq!(state.activate_index(0), Event::Activated(&Action::Wifi));
    assert_eq!(state.selected_index(), 0);
}

#[test]
fn a_submenu_opens_and_going_back_restores_the_activated_entry() {
    let mut state = MenuState::new(&ROOT);

    assert_eq!(state.activate_index(1), Event::Opened { depth: 1 });
    assert!(is_showing(&state, &NESTED));
    assert_eq!(state.selected_index(), 0);

    assert_eq!(state.handle(Input::Escape), Event::Closed { depth: 0 });
    assert_eq!(state.selected_index(), 1);
}

#[test]
fn a_blocking_entry_starts_its_operation() {
    let mut state = MenuState::new(&NESTED);

    assert_eq!(
        state.activate_index(1),
        Event::BlockingStarted(&Action::Start)
    );
    assert_eq!(state.blocking_action(), Some(&Action::Start));
    assert_eq!(state.selected_index(), 1);
}

#[test]
fn an_index_past_the_last_entry_changes_nothing() {
    let mut state = MenuState::new(&ROOT);
    let _ = state.handle(Input::Down);

    for index in [3, 4, usize::MAX] {
        assert_eq!(state.activate_index(index), Event::Ignored, "{index}");
        assert_eq!(state.selected_index(), 1);
        assert!(is_showing(&state, &ROOT));
    }
}

#[test]
fn an_empty_menu_has_no_index_to_activate() {
    let mut state = MenuState::new(&EMPTY);

    assert_eq!(state.activate_index(0), Event::Ignored);
    assert_eq!(state.selected_index(), 0);
}

#[test]
fn every_index_is_ignored_while_an_operation_blocks() {
    let mut state = MenuState::new(&NESTED);
    let _ = state.activate_index(1);

    for index in 0..3 {
        assert_eq!(state.activate_index(index), Event::Ignored, "{index}");
        assert_eq!(state.blocking_action(), Some(&Action::Start));
        assert_eq!(state.selected_index(), 1);
    }
}

#[test]
fn a_submenu_beyond_the_depth_limit_stays_closed() {
    let mut state = MenuState::new(&TOWER);

    for depth in 1..=MAX_MENU_DEPTH {
        assert_eq!(state.activate_index(0), Event::Opened { depth });
    }
    assert_eq!(state.activate_index(0), Event::DepthLimitReached);
    assert_eq!(state.depth(), MAX_MENU_DEPTH);
}
