# Access Request Automation - KPI Definitions

## Scenario

Access to the AI Video Creation tool is requested by email. A manager approves
it, an administrator grants the licence, and removal depends on someone
remembering to revoke it. This project replaces that with a form/request flow,
automated triage and approval, timed revocation and KPI reporting.

## Data contract

One row in `Requests` represents one request.

| Field | Type | Meaning |
|-------|------|---------|
| `request_id` | text | e.g. `REQ-0001` |
| `submitted_at` | datetime | when the requester submitted |
| `requester_name` | text | requester's name |
| `requester_email` | text | requester's email address |
| `requester_dept` | text | requester's department / cost centre |
| `tool` | text | service the access is for |
| `business_reason` | text | why access is needed |
| `manager` | text | approver |
| `decision` | enum | `approved` / `rejected` |
| `decision_at` | datetime | when the manager decided |
| `granted_at` | datetime | when access became active |
| `revoke_by` | date | date access must be removed |
| `revoked_at` | datetime/null | when access was removed |
| `status` | enum | `pending` / `approved` / `rejected` / `granted` / `revoked` |

`ActiveAccess` is the companion table in the same workbook. Columns:
`request_id`, `requester_name`, `requester_email`, `tool`, `revoke_by`,
`granted_at`. It contains one row per current grant and is used by the
revocation flow.

Lifecycle invariants (enforced by the seed generator and tests; the API does
not validate status transitions):

- `revoke_by > date(granted_at)`
- `decision_at > submitted_at`
- `revoked_at` is only set on a request that was granted
- a rejected request never has `granted_at`

## KPI definitions

### 1. Request volume (per week)

Formula: `COUNT(*)` grouped by ISO week of `submitted_at`.

Used for capacity and licence-budget planning.

### 2. Time-to-decision (business hours)

Formula: `business_hours_between(submitted_at, decision_at)`.

Business hours: Mon-Fri 08:00-17:00 SAST, excluding SA public holidays.
Report the median, not the mean.

### 3. SLA attainment %

Formula: `requests decided within target / all decided requests * 100`.

Targets: standard <= 8 business hours, urgent <= 2 business hours.
Target: >= 90%.

### 4. Overdue access (revocation compliance)

Formula: `COUNT(status = 'granted' AND revoke_by < today)`.

Target: 0.

Access that was granted and never revoked is an audit finding. The daily
revocation job removes access that is due, which keeps this KPI at zero.

### Optional: business-reason compliance %

Formula: `count(business_reason >= 15 characters and not "n/a"/"testing") / total * 100`.

Target: 100%. Measures request quality.

## Revocation rule

- A scheduled job runs daily at 06:00 SAST (off-peak workaround for Excel
  connector throttling; originally 08:00).
- It selects `ActiveAccess` rows with `revoke_by <= today` (SAST).
- For each due row, it deletes the `ActiveAccess` row, updates the matching
  `Requests` row to `status = revoked` with `revoked_at = now`, and sends a
  revocation email.
- The rule is idempotent: once removed, a row is not processed again.

KPI 4 uses the stricter `revoke_by < today` condition, so a missed run leaves
overdue rows visible.

## SLA rules

1. The clock starts at `submitted_at`.
2. The clock pauses while waiting on the requester for information. Manager
   approval time does not pause the clock.
3. Only business hours count. A request raised Friday 16:00 with an 8-hour
   target breaches Tuesday morning, not Sunday.
4. An urgent request that misses its 2-hour target is a breach even if it meets
   the standard target.
5. Business hours and 2026 SA public holidays are configured in `app/sla.py`;
   SLA targets and priority classes are configured in `config/sla.yaml`.
