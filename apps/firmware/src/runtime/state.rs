use ::menu::{Input, MenuState};

use crate::{
    hardware::{HardwareEvent, supply::Supply, touch::Touch},
    menu::{MAIN_MENU, view},
    modules::{self, ModuleEvent, ModuleStatus, Modules, Request},
    ui::{Gestures, Presentation, UiEvent, View},
};

/// A processed firmware state, suitable for displays and test assertions.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Snapshot {
    pub processed_events: u64,
    pub last_event: Option<HardwareEvent>,
    /// What the screen shows.
    pub view: View,
    /// Blocking menu operation holding input, if any.
    pub blocking: Option<Request>,
    /// Menu request raised by the last hardware event, if any.
    pub requested_action: Option<Request>,
    /// Module reports applied, counted separately from hardware events.
    pub reported_events: u64,
    /// What every module last reported or observed.
    pub modules: ModuleStatus,
    /// Whether the board gets enough power.
    pub supply: Supply,
}

impl Snapshot {
    /// The view together with how the player wants to see it.
    pub fn presentation(&self) -> Presentation {
        let preferences = self.modules.device.preferences;
        Presentation {
            view: self.view.clone(),
            orientation: preferences.orientation,
            backlight: preferences.brightness.backlight(),
        }
    }
}

/// The menu and the modules. The published [`Snapshot`] lives in the
/// caller's watch channel and is updated in place, so nothing is cloned per event.
pub(super) struct State {
    menu: MenuState<'static, Request>,
    gestures: Gestures,
    modules: Modules,
}

impl State {
    pub(super) fn new(modules: Modules) -> Self {
        Self {
            menu: MenuState::new(&MAIN_MENU),
            gestures: Gestures::default(),
            modules,
        }
    }

    pub(super) fn initial_snapshot(&self) -> Snapshot {
        let modules = ModuleStatus::default();
        let supply = Supply::default();
        Snapshot {
            processed_events: 0,
            last_event: None,
            view: view(&self.menu, &modules, supply, None),
            blocking: None,
            requested_action: None,
            reported_events: 0,
            modules,
            supply,
        }
    }

    pub(super) fn handle(&mut self, event: HardwareEvent, snapshot: &mut Snapshot) {
        self.modules.event(event, &mut snapshot.modules);
        snapshot.requested_action = match event {
            HardwareEvent::Touch(touch) => self.touch(touch, snapshot),
            HardwareEvent::Supply(supply) => {
                snapshot.supply = supply;
                None
            }
            HardwareEvent::Piece(_) => None,
        };
        if let Some(request) = snapshot.requested_action {
            self.modules.request(request);
        }
        self.refresh(snapshot);
        snapshot.processed_events += 1;
        snapshot.last_event = Some(event);
    }

    /// Presents a result a module reported, possibly from background work.
    pub(super) fn report(&mut self, event: ModuleEvent, snapshot: &mut Snapshot) {
        modules::report(event, &mut self.menu, &mut snapshot.modules);
        self.refresh(snapshot);
        snapshot.reported_events += 1;
    }

    /// Follows the finger and returns the request its tap raised, if any.
    fn touch(&mut self, touch: Option<Touch>, snapshot: &Snapshot) -> Option<Request> {
        let orientation = snapshot.modules.device.preferences.orientation;
        let touch = touch.map(|touch| touch.seen_from(orientation));
        let event = match self.gestures.follow(touch, &snapshot.view)? {
            UiEvent::Tapped(row) => self.menu.activate_index(row),
            UiEvent::Back => self.menu.handle(Input::Escape),
        };
        match event {
            ::menu::Event::Activated(action) | ::menu::Event::BlockingStarted(action) => {
                Some(*action)
            }
            ::menu::Event::BlockingAborted { escape_action, .. } => Some(*escape_action),
            ::menu::Event::ExternalAction(action) => Some(action),
            _ => None,
        }
    }

    fn refresh(&self, snapshot: &mut Snapshot) {
        snapshot.blocking = self.menu.blocking_action().copied();
        snapshot.view = view(
            &self.menu,
            &snapshot.modules,
            snapshot.supply,
            self.gestures.pressed(),
        );
    }
}
