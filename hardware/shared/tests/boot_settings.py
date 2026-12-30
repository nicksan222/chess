"""The boot settings that the image writes into `config.txt`, as each supported Pi reads them."""

import re
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
IMAGE = ROOT / "apps/firmware/yocto/kas/firmware.yml"

# What the meta-raspberrypi layer writes for its own variables: recipes-bsp/bootfiles/
# rpi-config_git.bb at the commit that the image names.
_LAYER_LINES = {
    ("ENABLE_I2C", "1"): ("dtparam=i2c1=on", "dtparam=i2c_arm=on"),
    ("ENABLE_SPI_BUS", "1"): ("dtparam=spi=on",),
    ("ENABLE_UART", "0"): ("enable_uart=0",),
    ("ENABLE_UART", "1"): ("enable_uart=1",),
}
_ASSIGNMENT = re.compile(r'^ +(?P<name>\w+) \.?= "(?P<value>.*)"$', re.MULTILINE)
# Anything else that reaches `config.txt`: an override such as `:append`, another operator, or
# a clock that the layer writes itself (`GPU_FREQ`, `CORE_FREQ`).
_UNREAD = re.compile(
    r'^ +(?!(?:RPI_EXTRA_CONFIG|ENABLE_\w+) \.?= ")'
    r"(?:RPI_EXTRA_CONFIG|ENABLE_|\w+_FREQ|OVER_VOLTAGE).*",
    re.MULTILINE,
)

# The sections that each Pi reads beside `[all]`: Raspberry Pi documentation, config.txt,
# "Conditional filters".
SECTIONS = {
    "Raspberry Pi 3 Model B": {"[pi3]"},
    "Raspberry Pi 3 Model B+": {"[pi3]", "[pi3+]"},
    "Raspberry Pi 3 Model A+": {"[pi3]", "[pi3+]"},
    "Raspberry Pi 4 Model B": {"[pi4]"},
    "Raspberry Pi Zero 2 W": {"[pi0]", "[pi0w]", "[pi02]"},
    "Raspberry Pi 5": {"[pi5]"},
}


def boot_lines(image: str) -> tuple[str, ...]:
    """Every line that the image adds, from top to bottom."""
    if unread := _UNREAD.search(image):
        raise ValueError(f"nobody wrote down what {unread[0].strip()} does")
    from_layer: list[str] = []
    own: list[str] = []
    for assignment in _ASSIGNMENT.finditer(image):
        name, value = assignment["name"], assignment["value"]
        if name == "RPI_EXTRA_CONFIG":
            own += value.removesuffix("\\n").split("\\n")
        elif name.startswith("ENABLE_"):
            if (name, value) not in _LAYER_LINES:
                raise ValueError(f"nobody wrote down what {name} = {value} does")
            from_layer += _LAYER_LINES[name, value]
    return (*from_layer, *own)


def lines_read_by(model: str, lines: Sequence[str]) -> tuple[str, ...]:
    """The lines that count on one Pi, without the names of the sections."""
    known = {"[all]"}.union(*SECTIONS.values())
    read: list[str] = []
    counts = True
    for line in lines:
        if line.startswith("["):
            if line not in known:
                raise ValueError(f"nobody wrote down which Pi reads {line}")
            counts = line == "[all]" or line in SECTIONS[model]
        elif counts:
            read.append(line)
    return tuple(read)
