"""Triage and routing rule tests."""

import pytest

from app.schema import RequestPriority
from app.triage import (
    priority_matrix,
    route_owner,
    load_routing_map,
    infer_impact_urgency,
)

class TestPriorityMatrix:
    """ITIL 4x4 matrix: (impact, urgency) -> P1-P4."""

    # P1 corners
    def test_impact1_urgency1_is_p1(self):
        assert priority_matrix(1, 1) == RequestPriority.P1

    def test_impact1_urgency2_is_p1(self):
        assert priority_matrix(1, 2) == RequestPriority.P1

    def test_impact2_urgency1_is_p1(self):
        assert priority_matrix(2, 1) == RequestPriority.P1

    # P2
    def test_impact1_urgency3_is_p2(self):
        assert priority_matrix(1, 3) == RequestPriority.P2

    def test_impact2_urgency2_is_p2(self):
        assert priority_matrix(2, 2) == RequestPriority.P2

    def test_impact3_urgency1_is_p2(self):
        assert priority_matrix(3, 1) == RequestPriority.P2

    def test_impact1_urgency4_is_p2(self):
        assert priority_matrix(1, 4) == RequestPriority.P2

    # (2, 3) and (3, 2) stay P2 on the ITIL matrix coded in triage.py
    def test_impact2_urgency3_is_p2(self):
        assert priority_matrix(2, 3) == RequestPriority.P2

    def test_impact3_urgency2_is_p2(self):
        assert priority_matrix(3, 2) == RequestPriority.P2

    # P3
    def test_impact4_urgency1_is_p3(self):
        assert priority_matrix(4, 1) == RequestPriority.P3

    # P4
    def test_impact4_urgency4_is_p4(self):
        assert priority_matrix(4, 4) == RequestPriority.P4

    def test_impact3_urgency3_is_p3(self):
        assert priority_matrix(3, 3) == RequestPriority.P3

    def test_impact4_urgency2_is_p3(self):
        assert priority_matrix(4, 2) == RequestPriority.P3

    # Invalid inputs
    def test_invalid_impact_raises(self):
        with pytest.raises(ValueError):
            priority_matrix(0, 2)
        with pytest.raises(ValueError):
            priority_matrix(5, 2)

    def test_invalid_urgency_raises(self):
        with pytest.raises(ValueError):
            priority_matrix(2, 0)
        with pytest.raises(ValueError):
            priority_matrix(2, 5)

class TestRouteOwner:
    """Keyword-based routing from business_reason text."""

    def test_video_keywords_route_to_ai_video_team(self):
        owner, team = route_owner("Need access to video recording tool")
        assert owner == "AI Video Team"
        assert team == "Digital Services"

    def test_licence_keywords_route_to_identity(self):
        owner, team = route_owner("Licence issue with Entra ID group")
        assert owner == "Identity & Access"
        assert team == "IT Operations"

    def test_billing_keywords_route_to_finance(self):
        owner, team = route_owner("Budget approval for new licences")
        assert owner == "Finance"
        assert team == "Business Services"

    def test_security_keywords_route_to_security(self):
        owner, team = route_owner("Audit finding: orphaned access risk")
        assert owner == "Security"
        assert team == "Risk & Compliance"

    def test_unknown_text_uses_default(self):
        owner, team = route_owner("Please help me with something")
        assert owner == "Service Desk"
        assert team == "IT Operations"

    def test_case_insensitive(self):
        owner, team = route_owner("VIDEO recording access needed")
        assert owner == "AI Video Team"

    def test_first_match_wins(self):
        # "video" rule appears before "licence" rule in default config
        owner, team = route_owner("Video licence problem")
        assert owner == "AI Video Team"

    def test_empty_string_uses_default(self):
        owner, team = route_owner("")
        assert owner == "Service Desk"

    def test_custom_routing_map(self):
        custom = {
            "routing_rules": [
                {"keywords": ["foo"], "owner": "Foo Team", "team": "Bar"}
            ],
            "default": {"owner": "Default", "team": "Default"},
        }
        owner, team = route_owner("foo bar", custom)
        assert owner == "Foo Team"
        assert team == "Bar"

class TestLoadRoutingMap:
    def test_returns_default_when_no_file(self):
        cfg = load_routing_map("/nonexistent/path.yaml")
        assert "routing_rules" in cfg
        assert "default" in cfg

    def test_loads_yaml_when_exists(self, tmp_path):
        p = tmp_path / "routing.yaml"
        p.write_text("routing_rules: []\ndefault:\n  owner: X\n  team: Y\n")
        cfg = load_routing_map(p)
        assert cfg["default"]["owner"] == "X"

class TestInferImpactUrgency:
    def test_defaults_to_p4(self):
        impact, urgency = infer_impact_urgency("Please grant access")
        assert impact == 4
        assert urgency == 4

    def test_detects_impact_keywords(self):
        impact, _ = infer_impact_urgency("Service is down")
        assert impact == 1

    def test_detects_urgency_keywords(self):
        _, urgency = infer_impact_urgency("Need this ASAP")
        assert urgency == 1
