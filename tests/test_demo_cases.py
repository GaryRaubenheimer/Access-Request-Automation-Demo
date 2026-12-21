"""Tests for the demo-case generator in app/demo_cases.py."""

from app import demo_cases
from app.triage import infer_impact_urgency, priority_matrix, route_owner


def _py(reason: str) -> tuple:
    impact, urgency = infer_impact_urgency(reason)
    priority = priority_matrix(impact, urgency).value
    return impact, urgency, priority, *route_owner(reason)


def _pa(reason: str) -> tuple:
    impact, urgency = demo_cases.power_impact(reason), demo_cases.power_urgency(reason)
    priority = demo_cases.power_priority(impact, urgency)
    return impact, urgency, priority, *demo_cases.power_route(reason)


def test_every_pool_reason_is_demo_safe():
    for reason in demo_cases.REASON_POOL:
        assert _py(reason) == _pa(reason), reason


def test_pool_covers_all_priorities_and_routing_outcomes():
    priorities = {_py(reason)[2] for reason in demo_cases.REASON_POOL}
    owners = {_py(reason)[3] for reason in demo_cases.REASON_POOL}
    assert priorities == {"P1", "P2", "P3", "P4"}
    assert owners == {
        "AI Video Team",
        "Security",
        "Finance",
        "Identity & Access",
        "Service Desk",
    }


def test_generate_cases_is_deterministic_with_seed():
    first = demo_cases.generate_cases(seed=7)
    second = demo_cases.generate_cases(seed=7)
    assert first == second
    assert len(first) == 3
    assert len({case["business_reason"] for case in first}) == 3
    assert len({case["requester_email"] for case in first}) == 3


def test_generated_cases_have_required_fields_and_agree():
    required = {
        "requester_name",
        "requester_dept",
        "tool",
        "business_reason",
        "revoke_by",
        "requester_email",
        "manager_email",
        "impact",
        "urgency",
        "priority",
        "owner",
        "team",
    }
    for case in demo_cases.generate_cases(seed=1):
        assert required <= set(case)
        assert _py(case["business_reason"]) == _pa(case["business_reason"])


def test_unseeded_generation_requests_a_fresh_seed(monkeypatch):
    calls = []

    def fake_new_seed():
        calls.append(True)
        return 123456

    monkeypatch.setattr(demo_cases, "_new_seed", fake_new_seed)
    demo_cases.generate_cases()
    demo_cases.generate_cases()
    assert len(calls) == 2


def test_main_prints_a_numeric_seed(monkeypatch, capsys):
    monkeypatch.setattr(demo_cases, "_new_seed", lambda: 654321)
    demo_cases.main([])
    output = capsys.readouterr().out
    assert "seed=654321" in output
