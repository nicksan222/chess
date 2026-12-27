//! Product menu composition; the modules own the requests behind it.

mod definition;
mod view;

pub use definition::MAIN_MENU;

pub(crate) use view::view;
