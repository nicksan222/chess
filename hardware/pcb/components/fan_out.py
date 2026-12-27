"""Lead every pin of a single part out to a via and let KiCad judge the copper.

Used by the tests only: a package whose stubs or vias would touch is found beside its
own file and not first on the full board.
"""

from collections import Counter

from pcb.harness import Circuit, Net, NetRoute, RouteStage, RoutingPlan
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
    """Add the escapes of the only part on a board and count KiCad's findings.

    The ``power`` nets go straight down to a plane, the others leave as signals do.
    """
    (part,) = circuit.components()
    signals = tuple(NetRoute(net) for net in circuit.net_type if net not in power)
    plan = RoutingPlan(part.reference, power, (), (RouteStage(nets=signals),))
    settings = RoutingSettings()
    route(circuit, plan, settings, areas)
    return copper_findings(circuit, DesignRules(settings, areas=areas))
