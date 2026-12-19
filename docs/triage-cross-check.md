# Triage cross-check: Power Automate vs `app/triage.py`

Compares impact, urgency, priority, owner and team between the Power Automate
flow and the Python reference implementation.

## Cases

`tests/data/triage_cases.csv` contains 29 reference cases (`TC-01` to `TC-29`),
pinned by `tests/test_triage_cases.py`.

- `core` (13 cases): prioritise these for a manual flow check. They cover every
  priority (P1-P4), every routing outcome and the known edge cases.
- `extended` (16 cases): remaining matrix cells and routing variants.

Coverage includes all 16 impact x urgency cells, all 5 routing outcomes,
first-match conflicts, word-boundary cases (`Headcount loading is slow`,
`New licences needed`), inference-order cases (`Minor outage on the service`,
`Need this soon`), uppercase/empty input and one documented substring quirk
(`Quick access request`).

Run the Python checks with:

```bash
.venv/bin/python -m pytest tests/test_triage_cases.py -q
```

## Running the flow check

Trigger the approval flow manually for each case and read the triage columns
from the new `Requests` row or from the Compose outputs in run history.

Use constant trigger inputs for fields that do not affect triage:

| Field | Value |
|-------|-------|
| Requester | `Triage Probe` |
| Requester email | `triage.probe@example.com` |
| Department | `Testing` |
| Tool | `Probe Tool` |
| Manager | `Approver` |
| Revoke-by | any future date |
| Business reason | the case string below |

Notes:

- Each run starts an approval. Read the triage row, then approve, reject or
  cancel the run so old approvals do not pile up.
- Impact and urgency expressions in the flow lowercase `business_reason`
  before matching. Routing does not: flow routing is case-sensitive, checks
  only the first keyword per rule (`video`, `security`, `billing`, `licence`)
  and matches substrings. See the README Limitations for the parity gap.
- If the manual trigger rejects an empty reason (TC-28), enter a single space.
  Python returns the same result for `" "` and `""`.
- Include the probe requester name and reason when identifying the Excel row.

## Expected values (Python reference)

| Case | Category | Business reason | Impact | Urgency | Priority | Owner | Team |
|------|----------|-----------------|:------:|:-------:|:--------:|-------|------|
| TC-01 | matrix | Critical outage: production line cannot record shifts | 1 | 1 | P1 | Service Desk | IT Operations |
| TC-02 | matrix | Service down, need it fixed today | 1 | 2 | P1 | Service Desk | IT Operations |
| TC-03 | matrix | Production down, resolve this week | 1 | 3 | P2 | Service Desk | IT Operations |
| TC-04 | matrix | Service unavailable, no rush | 1 | 4 | P2 | Service Desk | IT Operations |
| TC-05 | matrix | Intermittent failure, urgent | 2 | 1 | P1 | Service Desk | IT Operations |
| TC-06 | matrix | Degraded performance, fix within hours | 2 | 2 | P2 | Service Desk | IT Operations |
| TC-07 | matrix | Slow dashboard, few days is fine | 2 | 3 | P2 | Service Desk | IT Operations |
| TC-08 | matrix | Partial access loss, when possible | 2 | 4 | P3 | Identity & Access | IT Operations |
| TC-09 | matrix | Cosmetic issue, fix now | 3 | 1 | P2 | Service Desk | IT Operations |
| TC-10 | matrix | Minor glitch, today please | 3 | 2 | P2 | Service Desk | IT Operations |
| TC-11 | matrix | Annoying workaround, this week | 3 | 3 | P3 | Service Desk | IT Operations |
| TC-12 | matrix | Minor cosmetic issue on the dashboard | 3 | 4 | P3 | Service Desk | IT Operations |
| TC-13 | matrix | New starter access, urgent | 4 | 1 | P3 | Identity & Access | IT Operations |
| TC-14 | matrix | Provision licence, need it today | 4 | 2 | P3 | Identity & Access | IT Operations |
| TC-15 | matrix | Onboard new starter, by Friday | 4 | 3 | P4 | Service Desk | IT Operations |
| TC-16 | matrix | Please grant access | 4 | 4 | P4 | Identity & Access | IT Operations |
| TC-17 | routing | Need access to video recording tool | 4 | 4 | P4 | AI Video Team | Digital Services |
| TC-18 | routing | Audit finding: orphaned access risk | 4 | 4 | P4 | Security | Risk & Compliance |
| TC-19 | routing | Budget approval for new licences before quarter close | 4 | 4 | P4 | Finance | Business Services |
| TC-20 | routing | Licence issue with Entra ID group | 4 | 4 | P4 | Identity & Access | IT Operations |
| TC-21 | routing | Please help me with something | 4 | 4 | P4 | Service Desk | IT Operations |
| TC-22 | routing | ViDeO licence problem | 4 | 4 | P4 | AI Video Team | Digital Services |
| TC-23 | boundary | Headcount loading is slow | 2 | 4 | P3 | Service Desk | IT Operations |
| TC-24 | boundary | New licences needed | 4 | 4 | P4 | Service Desk | IT Operations |
| TC-25 | ordering | Minor outage on the service | 1 | 4 | P2 | Service Desk | IT Operations |
| TC-26 | ordering | Need this soon | 4 | 2 | P3 | Service Desk | IT Operations |
| TC-27 | case | URGENT: SERVICE IS DOWN | 1 | 1 | P1 | Service Desk | IT Operations |
| TC-28 | empty | *(empty)* | 4 | 4 | P4 | Service Desk | IT Operations |
| TC-29 | quirk | Quick access request | 3 | 4 | P3 | Identity & Access | IT Operations |

## Expected differences to check

1. **Routing word boundaries.** Python matches `\bkeyword\b`; the flow uses
   `contains()`. `ad` matches inside "headcount"/"loading" (TC-23) and
   `licence` inside "licences" (TC-24). Python routes both to Service Desk;
   the flow may route them to Identity & Access.
2. **Impact order.** Python scans levels 1 to 4, first match wins. `Minor outage
   on the service` (TC-25) matches `outage` (1) before `minor` (3).
3. **Urgency order.** `soon` is listed at urgency 2 and urgency 4. Python scans
   1 to 4, so `Need this soon` (TC-26) is urgency 2. Remove `soon` from level 4
   in both implementations if this is unintended.
4. **Priority matrix.** Confirm the flow's conditions reproduce all 16 cells.
5. **Substring quirk.** `Quick access request` (TC-29) returns impact 3 because
   `ui` occurs inside "quick". This is documented Python behaviour; if the
   heuristic changes, update the case in both places.

## Notes

- `Please grant access` (TC-16) routes to Identity & Access, not Service Desk,
  because `access` is an identity routing keyword.
- The flow writes the Excel row before approval, so triage values can be read
  even if the approval is not completed.
