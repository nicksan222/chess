"""Lead every pin of the parts out to a via and let KiCad judge the copper.

Used by the tests only: a package whose stubs or vias would touch is found beside its
own file and not first on the full board.
"""

from collections import Counter
from enum import StrEnum
from typing import cast

from pcb.harness import BoardComponent, Circuit, Net, NetRoute, RouteStage, RoutingPlan
from pcb.harness.base.pcbnew.design_rules import DesignRules, RuleArea
from pcb.harness.base.pcbnew.routing.run import route
from pcb.harness.base.pcbnew.routing.settings import RoutingSettings
from pcb.harness.base.pcbnew.rule_area_test import copper_findings


def fan_out[BoardNet: Net](
    circuit: Circuit[BoardNet],
    *,
    power: tuple[BoardNet, ...] = (),
    areas: tuple[RuleArea, ...] = (),
) -> Counter[str]:
    """Add the escapes of the parts on a small board and count KiCad's findings.

    The ``power`` nets go straight down to a plane and the others leave as signals do. A
    net that the package's own copper leads out gets no second escape.
    """
    parts = tuple(cast(BoardComponent[StrEnum], part) for part in circuit.components())
    led = {
        part.net(path.pin) for part in parts for path in part.definition.routing.paths
    }
    signals = tuple(
        NetRoute(net) for net in circuit.net_type if net not in led | set(power)
    )
    plan = RoutingPlan(parts[0].reference, power, (), (RouteStage(nets=signals),))
    settings = RoutingSettings()
    route(circuit, plan, settings, areas)
    return copper_findings(circuit, DesignRules(settings, areas=areas))
