"""The voltage on every signal line, against what the pins on it can read and survive.

`chips` holds one table per chip of the board, `raspberry_pi` the header, and `attached` the
screen module and a serial adapter, all written by hand from the makers' documents.
`power_states` lists the situations a board can be in. `readings` joins the three with the
circuit and returns the worst voltage of every pin. Everything is calculated and at rest:
edges, noise and the board's copper are not part of it.
"""
