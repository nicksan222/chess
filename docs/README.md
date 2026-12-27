# Documentation

Documents that span more than one part of the project. Each app, crate and hardware folder
also has its own README.

**To understand the product**, read these in order:

| Document | What it answers |
|---|---|
| [Architecture](architecture.md) | What is the product, and how do its parts fit together? |
| [Hardware design](hardware.md) | What is on the circuit board, and what is checked? |
| [Power](power.md) | How does it get its power, and what protects it? |
| [Host](host.md) | Which Raspberry Pi, pins, devices and boot settings does it use? |
| [CAD](cad.md) | How are the case and the plate made? |

**To build one:**

| Document | What it answers |
|---|---|
| [Engineering assumptions](pcb-assumptions.md) | What does the design rest on that nobody has shown yet? |
| [Fabrication](fabrication.md) | What do I order, and with which settings? |
| [Assembly](assembly.md) | In which order do the parts go together? |
| [Bring-up](bring-up.md) | How do I switch the first board on safely, and what do I measure? |

**To change it:** [Development](development.md) explains the tools, the checks and the CI.

**The design itself:** the [design](superpowers/specs/2026-12-24-final-hardware-design.md)
says what was decided and why, and its
[data sheet](superpowers/specs/2026-12-24-final-hardware-data.md) holds the numbers.
