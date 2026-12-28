"""Calculations and simulations of the signal lines.

`levels` looks at lines at rest, in every power state of the board. `clock_edges`,
`led_links` and `bus_edges` simulate edges on the routed tracks, and `crosstalk` calculates
what lines do to their neighbours. All results are calculated or simulated: none of them is
a measurement.
"""
