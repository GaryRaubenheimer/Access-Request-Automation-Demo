# Power Automate Setup Guide

How the implemented demo is structured and how to rebuild it. This is a
documentation guide for the demo scope: Power Automate, Excel/OneDrive, and
manager approval. It does not require Power Apps, SharePoint, Dataverse, or
Entra ID.

> The repository does not include an exported flow package. The steps below
> describe the actions, data contracts, and rules used by the demo. Where a
> Power Automate expression is environment-specific, build it from the rule
> described here and verify it against `app/triage.py`, `app/revocation.py`,
> and the tests.

## Prerequisites

- A Microsoft 365 account with Power Automate and OneDrive for Business.
- An Excel workbook stored in OneDrive for Business.
- The Excel tables below created before connecting the flows.
- Permission to send email and use the Excel/OneDrive connector.
- A manager/approver identity for testing.
- Optional: a test mailbox or redaction plan for screenshots/video.

## Workbook structure

Create one workbook, for example `AccessRequestDemo.xlsx`, in OneDrive. It
must contain two Excel tables with these exact names.

### Table `Requests`

One row represents one access request.

| Column | Type / format | Notes |
|---|---|---|
| `request_id` | Text | `REQ-0001`, `REQ-0002`, … |
| `submitted_at` | Date/time or ISO text | When the request is submitted |
| `requester_name` | Text | Generic demo identity |
| `requester_email` | Text | Generic demo email |
| `requester_dept` | Text | Department / cost centre |
| `tool` | Text | Service or tool requested |
| `business_reason` | Text | Required, at least 15 characters in the reference rules |
| `manager` | Text | Approver identity |
| `priority` | Text | `P1`, `P2`, `P3`, or `P4` |
| `impact` | Number | 1–4 |
| `urgency` | Number | 1–4 |
| `owner` | Text | Routed owner |
| `team` | Text | Routed team |
| `decision` | Text | `approved` or `rejected` when decided |
| `decision_at` | Date/time or ISO text | When the manager decided |
| `granted_at` | Date/time or ISO text | When access became active |
| `revoke_by` | Date | Date access must be removed |
| `revoked_at` | Date/time or ISO text | When access was removed |
| `status` | Text | `pending`, `approved`, `rejected`, `granted`, or `revoked` |

Use real Excel date values or a consistent ISO 8601 text format for dates.
Do not mix locale-formatted text dates with comparisons.

### Table `ActiveAccess`

Current grants only. One row per active grant.

| Column | Type / format | Notes |
|---|---|---|
| `request_id` | Text | Matches the `Requests` row |
| `requester_name` | Text | Copied from the request |
| `requester_email` | Text | Copied from the request |
| `tool` | Text | Copied from the request |
| `revoke_by` | Date | Copied from the request |
| `granted_at` | Date/time or ISO text | Copied from the grant |

The demo treats deletion of an `ActiveAccess` row as the access-removal
action. In a production integration this is where Entra ID group membership
would be removed.

### Sample rows

Example `Requests` row:

```csv
request_id,submitted_at,requester_name,requester_email,requester_dept,tool,business_reason,manager,priority,impact,urgency,owner,team,decision,decision_at,granted_at,revoke_by,revoked_at,status
REQ-0001,2026-02-09T09:00:00+02:00,Demo Requester,demo.requester@example.com,IT Demo,AI Video Creation Studio,Critical outage: media encoder unreachable,Demo Manager,P1,1,1,Service Desk,IT Operations,approved,2026-02-09T09:30:00+02:00,2026-02-09T10:00:00+02:00,2026-02-09,,granted
```

Example `ActiveAccess` row:

```csv
request_id,requester_name,requester_email,tool,revoke_by,granted_at
REQ-0001,Demo Requester,demo.requester@example.com,AI Video Creation Studio,2026-02-09,2026-02-09T10:00:00+02:00
```

When the revocation flow runs on 2026-02-09 or later, the `ActiveAccess`
row is deleted and the matching `Requests` row becomes `revoked`.

## Lifecycle

```text
pending -> granted (approval path)  -> revoked (daily sweep)
pending -> rejected (rejection path)
```

The `approved` status exists in the data contract as an optional
intermediate state but is not required for the demo flow. If the Power
Automate flow uses `approved` before `granted`, keep the KPI and revocation
rules consistent with the statuses you actually write.

## Flow 1 — Approval flow

**Trigger:** Manual trigger (`Manually trigger a flow`) — or whatever
existing manual trigger the demo uses. In production this is replaced by a
Power Apps form.

### Trigger inputs

Use inputs for the fields the requester supplies:

- Requester name
- Requester email
- Requester department / cost centre
- Tool
- Business reason
- Manager
- `revoke_by`

Validate required values where the trigger allows it. The reference rules
reject an empty/invalid email, require a business reason of at least 15
characters, and reject `revoke_by` in the past.

### Step 1 — Infer impact

Inspect the lower-cased business reason for impact keywords. First matching
level wins; default is 4.

| Impact | Meaning | Example keywords |
|---|---|---|
| 1 | Service down / critical | `down`, `outage`, `critical`, `production down`, `service unavailable` |
| 2 | Major degradation | `degraded`, `slow`, `partial`, `intermittent`, `major` |
| 3 | Minor issue | `minor`, `cosmetic`, `ui`, `annoying`, `workaround` |
| 4 | Low / standard request | `access`, `request`, `new`, `onboard`, `provision`, `licence`, `license` |

### Step 2 — Infer urgency

Inspect the same lower-cased text for urgency keywords; default is 4.

| Urgency | Meaning | Example keywords |
|---|---|---|
| 1 | Immediate | `now`, `immediately`, `urgent`, `critical`, `asap`, `emergency` |
| 2 | Hours | `today`, `hours`, `soon`, `morning`, `afternoon` |
| 3 | Days | `this week`, `days`, `few days`, `by friday` |
| 4 | Weeks / when possible | `when possible`, `eventually`, `no rush`, `whenever` |

> Note: `soon` appears in the documented urgency rules at more than one
> level. The Python reference scans 1→4, so it resolves to urgency 2. Keep
> both implementations aligned if this heuristic changes.

### Step 3 — Priority matrix

Map impact (rows) × urgency (columns) to P1–P4:

| Impact \ Urgency | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| **1** | P1 | P1 | P2 | P2 |
| **2** | P1 | P2 | P2 | P3 |
| **3** | P2 | P2 | P3 | P3 |
| **4** | P3 | P3 | P4 | P4 |

### Step 4 — Route owner and team

Apply rules in order; first matching rule wins. Match keywords as whole
words where possible (the Python reference uses `\bkeyword\b`). The current
demo rules are:

| Order | Keywords | Owner | Team |
|---|---|---|---|
| 1 | `video`, `recording`, `caption`, `stream` | AI Video Team | Digital Services |
| 2 | `security`, `audit`, `compliance`, `risk` | Security | Risk & Compliance |
| 3 | `billing`, `cost`, `budget`, `invoice` | Finance | Business Services |
| 4 | `licence`, `license`, `entra`, `ad`, `azure`, `group`, `access` | Identity & Access | IT Operations |
| Default | no match | Service Desk | IT Operations |

The keyword lists and matrix live in `config/routing.yaml` and
`app/triage.py`; the tests in `tests/test_triage.py` and
`tests/test_triage_cases.py` pin the expected results.

### Step 5 — Add a row to `Requests`

Append to the `Requests` table with:

- generated `request_id`
- `submitted_at` in SAST / ISO format
- requester, department, tool, business reason, manager
- computed `priority`, `impact`, `urgency`, `owner`, `team`
- `status = pending`
- `revoke_by`

### Step 6 — Start and wait for an approval

Use **Start and wait for an approval**:

- Approval type: **Approve/Reject – First to respond**
- Assigned to: the manager from the request
- Title / details: requester, department, tool, business reason, priority,
  owner, team, `revoke_by`

The demo handles **Approve** and **Reject**. Timeout and cancellation are
not separate branches in the current demo; add them for production.

### Step 7 — Approved branch

On approval:

1. Add a row to `ActiveAccess` with `request_id`, requester name, requester
   email, tool, `revoke_by`, and `granted_at`.
2. Send the approval email.
3. Update the matching `Requests` row:
   - `decision = approved`
   - `decision_at = decision time`
   - `granted_at = grant time`
   - `status = granted`

Example approval email content:

> Your access request for **{tool}** has been approved and granted.
>
> Requester: {requester_name}  
> Department: {requester_dept}  
> Priority: {priority}  
> Owner: {owner}  
> Team: {team}  
> Access must be revoked by: {revoke_by}

### Step 8 — Rejected branch

On rejection:

1. Send the rejection email.
2. Update the matching `Requests` row:
   - `decision = rejected`
   - `decision_at = decision time`
   - `status = rejected`

Do not create an `ActiveAccess` row.

Example rejection email content:

> Your access request for **{tool}** has been rejected.
>
> Requester: {requester_name}  
> Department: {requester_dept}  
> Priority: {priority}

## Flow 2 — Daily revocation flow

**Trigger:** Recurrence, daily at **06:00 South Africa time**
(`Africa/Johannesburg`, UTC+02:00, no daylight saving). Set the trigger time
zone explicitly rather than relying on the flow owner's local time, and set
**At these hours** / **At these minutes** explicitly (for example `6` / `0`)
to avoid drift. The demo originally ran at 08:00 SAST; it was moved to 06:00
SAST as an off-peak workaround for Excel connector throttling (see
[Known issues and workarounds](#known-issues-and-workarounds)).

### Step 1 — Find due `ActiveAccess` rows

List rows from `ActiveAccess` and select rows where:

```text
revoke_by <= today (SAST)
```

Use a date comparison, not a text comparison. In the Python reference this
is `app/revocation.is_due_for_revocation()` with `revoke_by <= today` in
SAST.

### Step 2 — For each due row

For each matching `ActiveAccess` row:

1. **Delete the `ActiveAccess` row** (key column `request_id`, key value
   `request_id`).
2. **Update the matching `Requests` row**:
   - `status = revoked`
   - `revoked_at = now`
3. **Send the revocation email** to the requester.

Example revocation email content:

> Access to **{tool}** for **{requester_name}** has been revoked.
>
> Request ID: {request_id}  
> Revoke by: {revoke_by}  
> Revoked at: {revoked_at}

### Idempotency

Once the `ActiveAccess` row is deleted, it is not returned by the next run.
Re-running the flow does not process the same grant again.

### Overdue KPI distinction

The daily sweep removes rows where `revoke_by <= today`. KPI 4 (overdue
access) counts `status = granted` rows where `revoke_by < today`. The
stricter KPI means a missed or failed daily run remains visible as overdue
until it is fixed.

## Known issues and workarounds

### Excel Online (Business) 429 throttling on scheduled runs

- **Symptom:** The Recurrence trigger completes in 0s, then `List rows present
  in a table` runs for roughly 15 minutes (observed: 14m44s with 2 retries)
  and fails with HTTP 429. The alert email says the flow is throttled or
  hitting an action limit for the connector. Manually resubmitting the failed
  run succeeds.
- **Cause:** Excel Online (Business) connector throttling. Microsoft's
  connector reference lists a limit of **100 API calls per connection per 60
  seconds**, and 429s can also come from Microsoft Graph/SharePoint/Excel
  service throttling, requests queued for too long, or repeated failures in a
  workbook session. Top-of-hour schedules and concurrent edits/OneDrive sync
  increase the risk.
- **Workaround in the demo:** The revocation trigger was moved from 08:00 SAST
  to **06:00 SAST** (off-peak) with the time zone set explicitly. If 08:00 SAST
  is required, set an exponential retry policy on the Excel actions and/or add
  a short Delay before `List rows` so the call lands after the top-of-hour
  peak. Keep `For each` concurrency at 1, avoid editing or syncing the
  workbook during the run, and stagger any other flows that use the same
  workbook/connection.
- **Durable fix:** The loop still makes up to three Excel calls per due row
  (`Update Access row`, `Delete Revoked row`, `Update Requests`), which can
  exceed 100 calls/60s on a day with many due rows. Replace those per-row
  Excel actions with one **Office Script** `Run script` action that reads,
  filters, updates and deletes in a single connector call, or move the data to
  a SharePoint list (higher limits and server-side date filtering).

## Permissions and connections

- Power Automate connection to OneDrive for Business / Excel.
- Power Automate connection to Office 365 Outlook (or the mail connector used
  by the flow).
- Approval action permission for the flow owner and approver.
- Access to the OneDrive workbook for the flow owner.
- For production: least-privilege service account, Entra ID/Graph permission
  scoped to the target group, and audit logging.

## End-to-end test checklist

1. Start from a clean `Requests` and `ActiveAccess` table.
2. Submit a request with business reason `Critical outage: media encoder
   unreachable`.
3. Confirm triage output: impact 1, urgency 1, priority P1, owner Service
   Desk, team IT Operations.
4. Confirm the `Requests` row is `pending`.
5. Approve the request.
6. Confirm the `ActiveAccess` row is created and `Requests` is `granted`.
7. Submit and reject a second request; confirm no `ActiveAccess` row and
   `Requests` status `rejected`.
8. With a request due today, run the revocation flow manually.
9. Confirm the `ActiveAccess` row is deleted, `Requests` is `revoked`, and
   the revocation email is sent.
10. Run the revocation flow again and confirm no duplicate action.
11. Confirm all test data uses generic demo identities and no personal
    account information appears in screenshots.

## Optional export

If a sanitized Power Automate solution or flow export is available, add it
to the repository only after removing environment IDs, connection
references, and any personal data. The written guide above remains the
source of truth for the demo rules.
