"""
Triage and routing rules for access requests. Pure functions, no I/O.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TypedDict

import yaml

from app.schema import RequestPriority


class RoutingRule(TypedDict):
    keywords: list[str]
    owner: str
    team: str


class RoutingConfig(TypedDict):
    routing_rules: list[RoutingRule]
    default: RoutingRule


# ──────────────────────────────────────────────────────────────
# Priority matrix (ITIL 4×4)
# ──────────────────────────────────────────────────────────────

# impact: 1=Service down, 2=Major degradation, 3=Minor, 4=Low/Request
# urgency: 1=Immediate, 2=Hours, 3=Days, 4=Weeks
# Returns RequestPriority enum (P1=Critical … P4=Low)

_PRIORITY_MATRIX: dict[int, dict[int, RequestPriority]] = {
    1: {1: RequestPriority.P1, 2: RequestPriority.P1, 3: RequestPriority.P2, 4: RequestPriority.P2},
    2: {1: RequestPriority.P1, 2: RequestPriority.P2, 3: RequestPriority.P2, 4: RequestPriority.P3},
    3: {1: RequestPriority.P2, 2: RequestPriority.P2, 3: RequestPriority.P3, 4: RequestPriority.P3},
    4: {1: RequestPriority.P3, 2: RequestPriority.P3, 3: RequestPriority.P4, 4: RequestPriority.P4},
}


def priority_matrix(impact: int, urgency: int) -> RequestPriority:
    """
    Map (impact, urgency) → priority.

    Args:
        impact: 1-4 (1 = highest impact)
        urgency: 1-4 (1 = highest urgency)

    Returns:
        RequestPriority enum member.

    Raises:
        ValueError: if impact or urgency not in 1..4
    """
    if not (1 <= impact <= 4 and 1 <= urgency <= 4):
        raise ValueError("impact and urgency must be between 1 and 4")
    return _PRIORITY_MATRIX[impact][urgency]


# ──────────────────────────────────────────────────────────────
# Routing
# ──────────────────────────────────────────────────────────────

_DEFAULT_ROUTING_CONFIG: RoutingConfig = {
    "routing_rules": [
        {
            "keywords": ["video", "recording", "caption", "stream"],
            "owner": "AI Video Team",
            "team": "Digital Services",
        },
        {
            "keywords": ["security", "audit", "compliance", "risk"],
            "owner": "Security",
            "team": "Risk & Compliance",
        },
        {
            "keywords": ["billing", "cost", "budget", "invoice"],
            "owner": "Finance",
            "team": "Business Services",
        },
        {
            "keywords": ["licence", "license", "entra", "ad", "azure", "group", "access"],
            "owner": "Identity & Access",
            "team": "IT Operations",
        },
    ],
    "default": {"owner": "Service Desk", "team": "IT Operations"},
}


def default_routing_path() -> Path:
    return Path(__file__).resolve().parents[1] / "config" / "routing.yaml"


def load_routing_map(path: str | Path | None = None) -> RoutingConfig:
    """
    Load routing config from YAML. Falls back to built-in defaults if file missing.
    """
    if path is None:
        path = default_routing_path()

    p = Path(path)
    if not p.exists():
        return _DEFAULT_ROUTING_CONFIG

    with p.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not data:
        return _DEFAULT_ROUTING_CONFIG
    # Merge with defaults for safety
    merged = _DEFAULT_ROUTING_CONFIG.copy()
    merged.update(data)
    return merged


def route_owner(
    business_reason: str,
    routing_map: RoutingConfig | None = None,
) -> tuple[str, str]:
    """
    Determine owner and team from business_reason text.

    Args:
        business_reason: Free-text reason from the request form.
        routing_map: Optional pre-loaded config (uses defaults if None).

    Returns:
        (owner, team) tuple.
    """
    if routing_map is None:
        routing_map = load_routing_map()

    text = (business_reason or "").lower()
    for rule in routing_map.get("routing_rules", []):
        for kw in rule.get("keywords", []):
            if re.search(rf"\b{re.escape(kw.lower())}\b", text):
                return rule["owner"], rule["team"]

    default = routing_map.get("default", _DEFAULT_ROUTING_CONFIG["default"])
    return default["owner"], default["team"]


# ──────────────────────────────────────────────────────────────
# Convenience: infer priority from text (for seed/demo)
# ──────────────────────────────────────────────────────────────

_IMPACT_KEYWORDS: dict[int, list[str]] = {
    1: ["down", "outage", "critical", "production down", "service unavailable"],
    2: ["degraded", "slow", "partial", "intermittent", "major"],
    3: ["minor", "cosmetic", "ui", "annoying", "workaround"],
    4: ["access", "request", "new", "onboard", "provision", "licence", "license"],
}

_URGENCY_KEYWORDS: dict[int, list[str]] = {
    1: ["now", "immediately", "urgent", "critical", "asap", "emergency"],
    2: ["today", "hours", "soon", "morning", "afternoon"],
    3: ["this week", "days", "few days", "by friday"],
    4: ["when possible", "soon", "eventually", "no rush", "whenever"],
}


def infer_impact_urgency(text: str) -> tuple[int, int]:
    """
    Heuristic: scan business_reason for impact/urgency keywords.
    Returns (impact, urgency) each 1-4. Defaults to (4, 4) = P4.
    """
    t = (text or "").lower()
    impact = 4
    urgency = 4

    for level, kws in _IMPACT_KEYWORDS.items():
        if any(kw in t for kw in kws):
            impact = level
            break

    for level, kws in _URGENCY_KEYWORDS.items():
        if any(kw in t for kw in kws):
            urgency = level
            break

    return impact, urgency
