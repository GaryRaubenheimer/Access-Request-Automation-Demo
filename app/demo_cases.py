"""Generate randomised demo cases for the Power Automate access-request flow.

Why
---
The Power Automate flows are the deliverable; ``app/triage.py`` is the
reference / QA harness. To demo the flow end to end we need a handful of
realistic requests whose trigger inputs can be pasted into the manual trigger,
plus the expected triage output to cross-check against the flow's results.

The routing expressions in the flow are case-sensitive and only check the
first keyword per rule (see the README "Limitations" section), so this
generator only emits business reasons where the Power Automate emulation and
the Python reference agree. That keeps the demo cross-check green.

Usage
-----
    python -m app.demo_cases                 # 3 random cases
    python -m app.demo_cases --seed 7        # reproducible run
    python -m app.demo_cases --count 5       # more cases
"""

from __future__ import annotations

import argparse
import random
import secrets
from datetime import date, timedelta

from app.triage import infer_impact_urgency, priority_matrix, route_owner

# ---------------------------------------------------------------------------
# Power Automate emulation
# ---------------------------------------------------------------------------
# Mirrors the flow expressions exactly (``text_3`` is the business reason).
# Impact/urgency lowercase the text first; routing does not (case-sensitive)
# and only checks the first keyword per rule. Keep this in sync with the flow.


def _lower(text: str | None) -> str:
    return (text or "").lower()


def power_impact(text: str | None) -> int:
    t = _lower(text)
    if any(k in t for k in ("down", "outage", "critical", "production down", "service unavailable")):
        return 1
    if any(k in t for k in ("degraded", "slow", "partial", "intermittent", "major")):
        return 2
    if any(k in t for k in ("minor", "cosmetic", "ui", "annoying", "workaround")):
        return 3
    if any(k in t for k in ("access", "request", "new", "onboard", "provision", "licence", "license")):
        return 4
    return 4


def power_urgency(text: str | None) -> int:
    t = _lower(text)
    if any(k in t for k in ("now", "immediately", "urgent", "critical", "asap", "emergency")):
        return 1
    if any(k in t for k in ("today", "hours", "soon", "morning", "afternoon")):
        return 2
    if any(k in t for k in ("this week", "days", "few days", "by friday")):
        return 3
    if any(k in t for k in ("when possible", "soon", "eventually", "no rush", "whenever")):
        return 4
    return 4


_PRIORITY_MATRIX = {
    1: {1: "P1", 2: "P1", 3: "P2", 4: "P2"},
    2: {1: "P1", 2: "P2", 3: "P2", 4: "P3"},
    3: {1: "P2", 2: "P2", 3: "P3", 4: "P3"},
    4: {1: "P3", 2: "P3", 3: "P4", 4: "P4"},
}


def power_priority(impact: int, urgency: int) -> str:
    return _PRIORITY_MATRIX[impact][urgency]


def power_route(text: str | None) -> tuple[str, str]:
    # Raw text, case-sensitive, substring match, first rule wins, and only the
    # first keyword of each rule is implemented in the flow.
    t = text or ""
    if "video" in t:
        return "AI Video Team", "Digital Services"
    if "security" in t:
        return "Security", "Risk & Compliance"
    if "billing" in t:
        return "Finance", "Business Services"
    if "licence" in t:
        return "Identity & Access", "IT Operations"
    return "Service Desk", "IT Operations"


# ---------------------------------------------------------------------------
# Curated business reasons (demo-safe: flow keywords are lower-case)
# ---------------------------------------------------------------------------
# Covers every priority (P1-P4) and every routing outcome. All reasons are
# verified demo-safe by tests/test_demo_cases.py.

REASON_POOL = [
    # P1
    "Critical outage: media encoder unreachable",
    "Emergency: streaming encoder down before customer demo",
    "Critical security outage in the billing portal",
    "Critical billing outage blocking invoice processing",
    # P2
    "Service is down, production line cannot record shifts",
    "Minor outage on the service",
    "Degraded security monitoring, fix within hours",
    "Slow billing reconciliation, today please",
    # P3
    "Slow video uploads from regional offices",
    "UI annoying when switching between projects",
    "Provision licence, need it today",
    "Minor security review, this week",
    "Minor billing report issue, this week",
    # P4
    "Need access to video recording tool for onboarding new hires",
    "Need licence renewal for captioning tool",
    "Request to provision streaming encoder for marketing",
    "security access request for the media library",
    "New billing request for the finance team",
]

# (requester_name, requester_email, requester_dept, manager_email)
REQUESTERS = [
    ("Thandi Mkhize", "thandi.mkhize@example.com", "Manufacturing", "sipho.dlamini@example.com"),
    ("Liam van der Walt", "liam.vanderwalt@example.com", "Engineering", "sipho.dlamini@example.com"),
    ("Nomsa Khumalo", "nomsa.khumalo@example.com", "Finance", "grace.mokoena@example.com"),
    ("David Osei", "david.osei@example.com", "IT Operations", "grace.mokoena@example.com"),
    ("Zinhle Radebe", "zinhle.radebe@example.com", "HR", "grace.mokoena@example.com"),
    ("Carlos Mendez", "carlos.mendez@example.com", "Supply Chain", "sipho.dlamini@example.com"),
    ("Aisha Patel", "aisha.patel@example.com", "Marketing", "grace.mokoena@example.com"),
]

TOOLS = [
    "AI Video Creation Studio",
    "Video Captioning Service",
    "Streaming Media Encoder",
    "ERP Finance Module",
    "HR Self-Service Portal",
    "Supply Chain Tracker",
    "Design Workstation",
]


# ---------------------------------------------------------------------------
# Triage helpers
# ---------------------------------------------------------------------------


def _py_triage(reason: str) -> tuple[int, int, str, str, str]:
    impact, urgency = infer_impact_urgency(reason)
    priority = priority_matrix(impact, urgency).value
    owner, team = route_owner(reason)
    return impact, urgency, priority, owner, team


def _pa_triage(reason: str) -> tuple[int, int, str, str, str]:
    impact, urgency = power_impact(reason), power_urgency(reason)
    owner, team = power_route(reason)
    return impact, urgency, power_priority(impact, urgency), owner, team


def demo_safe_reasons() -> list[str]:
    """Return only reasons where the flow emulation agrees with Python."""
    return [reason for reason in REASON_POOL if _py_triage(reason) == _pa_triage(reason)]


def _pick(pool: list[str], count: int, rng: random.Random) -> list[str]:
    if count >= len(pool):
        return list(pool)

    items = pool[:]
    rng.shuffle(items)

    chosen: list[str] = []
    used_priority: set[str] = set()
    used_owner: set[str] = set()
    # Prefer variety: a different priority and owner per case.
    for reason in items:
        _, _, priority, owner, _ = _py_triage(reason)
        if priority not in used_priority and owner not in used_owner:
            chosen.append(reason)
            used_priority.add(priority)
            used_owner.add(owner)
        if len(chosen) == count:
            return chosen

    # Fall back to any remaining distinct reasons.
    for reason in items:
        if len(chosen) == count:
            break
        if reason not in chosen:
            chosen.append(reason)
    return chosen


def _sample_distinct(items: list, count: int, rng: random.Random) -> list:
    """Pick ``count`` items, distinct until the pool is exhausted."""
    result: list = []
    while len(result) < count:
        block = items[:]
        rng.shuffle(block)
        result.extend(block)
    return result[:count]


def _new_seed() -> int:
    """Return a fresh, printable seed for an unseeded demo run."""
    return secrets.randbelow(900_000) + 100_000


def generate_cases(count: int = 3, seed: int | None = None) -> list[dict]:
    """Build ``count`` random demo cases with trigger inputs and expectations."""
    rng = random.Random(seed if seed is not None else _new_seed())
    pool = demo_safe_reasons()
    reasons = _pick(pool, count, rng)
    requesters = _sample_distinct(REQUESTERS, count, rng)
    tools = _sample_distinct(TOOLS, count, rng)
    cases: list[dict] = []

    for reason, requester, tool in zip(reasons, requesters, tools):
        name, email, dept, manager_email = requester
        revoke_by = date.today() + timedelta(days=rng.randint(30, 90))
        impact, urgency, priority, owner, team = _py_triage(reason)

        cases.append(
            {
                "requester_name": name,
                "requester_dept": dept,
                "tool": tool,
                "business_reason": reason,
                "revoke_by": revoke_by.isoformat(),
                "requester_email": email,
                "manager_email": manager_email,
                "impact": impact,
                "urgency": urgency,
                "priority": priority,
                "owner": owner,
                "team": team,
            }
        )

    return cases


# ---------------------------------------------------------------------------
# Output formatting
# ---------------------------------------------------------------------------


def format_case(index: int, total: int, case: dict) -> str:
    return "\n".join(
        [
            f"CASE {index} of {total}",
            "  -- paste into the manual flow trigger --",
            f"  requester_name  : {case['requester_name']}",
            f"  requester_dept  : {case['requester_dept']}",
            f"  tool            : {case['tool']}",
            f"  business_reason : {case['business_reason']}",
            f"  revoke_by       : {case['revoke_by']}",
            f"  requester_email : {case['requester_email']}",
            f"  manager_email   : {case['manager_email']}",
            "",
            "  -- expected result (cross-check the flow's Compose outputs) --",
            f"  impact   : {case['impact']}",
            f"  urgency  : {case['urgency']}",
            f"  priority : {case['priority']}",
            f"  owner    : {case['owner']}",
            f"  team     : {case['team']}",
        ]
    )


def format_summary(cases: list[dict]) -> str:
    lines = ["Summary", f"  {'#':<2} {'Priority':<9} {'Owner':<20} Business reason"]
    for index, case in enumerate(cases, 1):
        lines.append(
            f"  {index:<2} {case['priority']:<9} {case['owner']:<20} {case['business_reason']}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Generate random Power Automate demo cases with expected triage."
    )
    parser.add_argument("--count", type=int, default=3, help="number of cases (default 3)")
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="random seed for reproducibility (a fresh random seed is used by default)",
    )
    args = parser.parse_args(argv)

    seed = args.seed if args.seed is not None else _new_seed()
    cases = generate_cases(count=args.count, seed=seed)
    banner = "=" * 72

    print(banner)
    print("Access Request - Power Automate demo cases")
    print(f"generated {date.today().isoformat()}   seed={seed}   count={len(cases)}")
    print(banner)
    for index, case in enumerate(cases, 1):
        print()
        print(format_case(index, len(cases), case))
    print()
    print(banner)
    print(format_summary(cases))
    print(banner)
    print("Notes:")
    print("- Field names are inferred from the manual-trigger labels and may be")
    print("  truncated in the UI; match them to your actual flow input names.")
    print("- Only demo-safe reasons are emitted, so Power Automate routing agrees")
    print("  with the Python reference for every generated case.")


if __name__ == "__main__":
    main()
