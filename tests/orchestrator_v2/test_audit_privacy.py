"""The price of privacy: local's cost per solved task minus the cheapest cloud tier's."""
from backend.orchestrator.agentbench.stats import task_rate
from backend.orchestrator.audit.verdict import (
    Assumptions, CloudSide, Evidence, breakeven_cloud_cost, cheapest_tier, cloud_cost_per_solved,
    local_cost_per_solved, price_of_privacy,
)

A = Assumptions(tasks_per_month=200)


def ev(solved: int, tasks: int = 10) -> Evidence:
    return Evidence(rate=task_rate({f"t{i}": [i < solved] for i in range(tasks)}),
                    minutes_per_attempt=10.0, tier="test-verified", label="fake")


def side(usd: float, resolved: float, tasks: int = 10) -> CloudSide:
    return CloudSide("c", tasks, resolved, 0.0, usd, usd, usd)


def test_local_cost_is_the_breakeven_cloud_cost():
    assert local_cost_per_solved(ev(5), A) == breakeven_cloud_cost(ev(5), A) > 0


def test_local_solves_nothing_has_no_cost():
    assert local_cost_per_solved(ev(0), A) is None
    assert price_of_privacy(local_cost_per_solved(ev(0), A), 0.5) is None


def test_free_cloud_price_equals_local_cost():
    local = local_cost_per_solved(ev(5), A)
    assert price_of_privacy(local, cloud_cost_per_solved(side(0.0, 10))) == local


def test_cloud_solves_nothing_has_no_price():
    assert cloud_cost_per_solved(side(1.0, 0)) is None
    assert price_of_privacy(1.0, None) is None


def test_cloud_cost_divides_by_solve_share():
    assert cloud_cost_per_solved(side(1.0, 5)) == 2.0


def test_cheapest_is_by_cost_per_solved_not_name():
    tiers = {"cheap-sticker": side(0.10, 2), "pricey-sticker": side(0.30, 10),
             "dead": side(0.0, 0)}
    assert cheapest_tier(tiers) == "pricey-sticker"  # 0.30 per solved beats 0.50
    assert cheapest_tier({"dead": side(0.0, 0)}) is None
