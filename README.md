# Access Request Automation — Power Automate Demo

A Power Automate portfolio project that turns an email-based access request into
a triaged, approved, time-limited access lifecycle with a daily revocation sweep
and audit-ready data.

> **Power Automate with Excel/OneDrive is the deliverable.** The FastAPI/SQLite
> service and 100-test pytest suite are a supporting QA and parity harness, not
> the production deployment.

**Tech stack:** Power Automate · Excel/OneDrive · Python 3.12 · FastAPI ·
SQLite · pytest · Docker

![Implemented approval and revocation process](docs/process-map.implemented.png)

## Demo video

> 🎥 **Walkthrough video:** _link coming soon_

## The problem

Today, access requests live in email threads. A requester emails their manager
or the service desk, someone manually reviews the request between other work,
forwards it for approval, and an administrator then logs in and grants access by
hand. Expiry dates are tracked, if at all, in a spreadsheet or someone's
calendar, so removing access depends on someone remembering to do it later.

That creates a lot of avoidable busy work: copying request details between
emails and spreadsheets, chasing approvals, matching each grant back to its
request, and sending confirmation and revocation emails by hand. It also makes
prioritisation inconsistent, hides the status of a request, leaves no reliable
audit trail, and makes service performance hard to measure. Worst of all, access
can outlive its purpose, creating a security and compliance risk.

The AS-IS process map is in
[`docs/process-map.as-is.drawio.png`](docs/process-map.as-is.drawio.png).

## The solution

Two Power Automate flows plus an Excel workbook and a small KPI design.

### 1. Approval flow

- Captures requester name/email, department, tool, business reason, manager and
  `revoke_by`.
- Infers impact and urgency from the business reason (1–4; default 4).
- Maps impact × urgency through a 4×4 ITIL-style matrix to P1–P4.
- Routes to an owner and team by ordered keyword rules; first match wins.
- Logs the request in Excel `Requests` as `pending` and sends a manager Power
  Automate approval.
- **Approve:** adds an `ActiveAccess` row, emails the requester and marks the
  request `granted`. **Reject:** emails the requester and marks it `rejected`.

### 2. Daily revocation flow

- Runs daily at 06:00 SAST (off-peak; moved from 08:00 to reduce Excel connector
  throttling — see [Limitations](#limitations)).
- Finds `ActiveAccess` rows where `revoke_by <= today`, deletes each row, marks
  the matching `Requests` row `revoked` with `revoked_at`, and emails the
  requester.
- Safe to re-run: a deleted row is not selected again.

### 3. KPIs

Defined in [`docs/kpi-definitions.md`](docs/kpi-definitions.md): request volume
per ISO week, median time-to-decision in business hours, SLA attainment %
(target ≥ 90%), and overdue access (target 0).

Business hours are Monday–Friday, 08:00–17:00 SAST, excluding 2026 South
African public holidays. P1 targets 2 business hours; P2–P4 target 8.

## How triage works

Impact and urgency are inferred from keywords in the business reason on a 1–4
scale (1 = highest). The first matching level wins; the default is 4.

| Score | Impact keywords | Urgency keywords |
|:---:|---|---|
| 1 | `down`, `outage`, `critical`, `production down`, `service unavailable` | `now`, `immediately`, `urgent`, `critical`, `asap`, `emergency` |
| 2 | `degraded`, `slow`, `partial`, `intermittent`, `major` | `today`, `hours`, `soon`, `morning`, `afternoon` |
| 3 | `minor`, `cosmetic`, `ui`, `annoying`, `workaround` | `this week`, `days`, `few days`, `by friday` |
| 4 | `access`, `request`, `new`, `onboard`, `provision`, `licence`, `license` | `when possible`, `soon`, `eventually`, `no rush`, `whenever` |

### Priority matrix

| Impact \ Urgency | 1 | 2 | 3 | 4 |
|:---:|:---:|:---:|:---:|:---:|
| **1** | P1 | P1 | P2 | P2 |
| **2** | P1 | P2 | P2 | P3 |
| **3** | P2 | P2 | P3 | P3 |
| **4** | P3 | P3 | P4 | P4 |

The matrix turns impact × urgency into a priority band, from **P1** (highest
priority — critical/urgent, 2-business-hour target) through **P2** (high) and
**P3** (medium) to **P4** (lowest/standard); P2–P4 share the 8-business-hour
target.

### Routing

Ordered rules; first match wins. Unmatched requests go to the Service Desk.

| Order | Keywords | Owner | Team |
|:---:|---|---|---|
| 1 | `video`, `recording`, `caption`, `stream` | AI Video Team | Digital Services |
| 2 | `security`, `audit`, `compliance`, `risk` | Security | Risk & Compliance |
| 3 | `billing`, `cost`, `budget`, `invoice` | Finance | Business Services |
| 4 | `licence`, `license`, `entra`, `ad`, `azure`, `group`, `access` | Identity & Access | IT Operations |
| Default | no match | Service Desk | IT Operations |

**Example:** "Critical outage: media encoder unreachable" → impact 1, urgency 1,
priority P1, no routing keyword → Service Desk / IT Operations.

The rule lists live in [`config/routing.yaml`](config/routing.yaml) and
[`app/triage.py`](app/triage.py).

## Production targets

This demo uses the tenant capabilities available for it (no Power Apps Forms,
SharePoint/Dataverse or Entra ID). The production target would be:

| Area | Implemented demo | Production target |
|---|---|---|
| Intake | Manual Power Automate trigger | Power Apps / Microsoft Forms |
| Request store | Excel `Requests` table in OneDrive | SharePoint / Dataverse |
| Access register | Excel `ActiveAccess` table | Entra ID group membership |
| Revocation action | Delete `ActiveAccess` row | Remove user from Entra ID group |
| Approval | Power Automate approval (approve/reject) | Add timeout and cancellation branches |
| Reporting | KPI definitions + seed data | Power BI dashboard |

## Evidence

### Approval flow

![Power Automate approval flow designer](docs/evidence/02-approval-flow-designer.png)

### Access granted

![ActiveAccess row created on approval](docs/evidence/06-active-access-row.png)

### Request revoked

![Requests row marked revoked](docs/evidence/11-requests-row-revoked.png)

More screenshots and capture rules:
[`docs/evidence/README.md`](docs/evidence/README.md).

## Run the demo

### Power Automate walkthrough

1. Reset `Requests` and `ActiveAccess` to a clean state.
2. Generate three demo cases with copy-paste trigger inputs and expected
   impact, urgency, priority, owner and team:

   ```bash
   ./run_demo_cases.sh                             # or double-click DemoCases.desktop
   .venv/bin/python -m app.demo_cases --seed 7     # reproducible
   ```

   The generator only emits demo-safe reasons where the Power Automate flow and
   Python reference agree.
3. Paste a case into the manual trigger and run the approval flow; compare its
   triage output with the expected values.
4. Approve or reject; confirm `ActiveAccess` gains a row on approval and
   `Requests` shows `granted` or `rejected`.
5. Run the revocation flow manually for a due row; confirm the `ActiveAccess`
   row is deleted, `Requests` becomes `revoked` with `revoked_at`, and the
   requester email is sent. Re-run to confirm idempotency.

### QA harness and tests

The Python FastAPI/SQLite service mirrors the triage, SLA and revocation rules
so edge cases can be tested deterministically without a tenant. See
[`docs/flow-python-mapping.md`](docs/flow-python-mapping.md).

#### Manual install (Python 3.12+)

1. Create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Run the test suite:

   ```bash
   python -m pytest -q              # 100 passed
   ```

4. Regenerate the deterministic seed data (optional):

   ```bash
   python -m app.seed               # 20 rows to data/seed_requests.csv
   ```

5. Start the API at `http://localhost:8000`:

   ```bash
   uvicorn app.main:app --reload
   ```

6. In a second terminal, check health and list requests:

   ```bash
   curl http://localhost:8000/health      # {"status":"ok"}
   curl http://localhost:8000/requests
   ```

   Interactive API docs are at `http://localhost:8000/docs`. Stop the server
   with `Ctrl+C`. SQLite data is stored at `data/demo.db` by default; override
   with `DB_PATH=/path/to/file.db`.

#### Docker

Requires Docker Engine and Docker Compose v2.

1. Build and start the API in the background:

   ```bash
   docker compose up -d --build
   ```

2. Check health and follow logs:

   ```bash
   curl http://localhost:8000/health
   docker compose logs -f api
   ```

3. Stop the container:

   ```bash
   docker compose down              # add -v to also delete the demo-data volume
   ```

   The compose setup exposes port `8000`, sets `TZ=Africa/Johannesburg`, and
   persists SQLite data in the `demo-data` volume at `/data/demo.db`.

The 29-case triage cross-check lives in
[`tests/data/triage_cases.csv`](tests/data/triage_cases.csv) and is explained in
[`docs/triage-cross-check.md`](docs/triage-cross-check.md).

## Limitations

- **Excel is not a production store.** Excel/OneDrive holds the request and
  access tables; revocation deletes the `ActiveAccess` row instead of removing
  Entra ID group membership.
- **Excel connector throttling:** the scheduled revocation flow's
  `List rows present in a table` action returned HTTP 429 at 08:00 SAST; the
  demo works around this by running at 06:00 SAST. High-volume days can still
  throttle; the production fix is to batch Excel work with an Office Script or
  move the register to a SharePoint list. See
  [`docs/setup-power-automate.md#known-issues-and-workarounds`](docs/setup-power-automate.md#known-issues-and-workarounds).
- **Routing parity gap:** Power Automate routing is case-sensitive, checks only
  the first keyword per rule (`video`, `security`, `billing`, `licence`), and
  matches substrings, while `app/triage.py` lowercases, checks the full keyword
  lists and uses word-boundary matching. `app/demo_cases.py` only emits cases
  where the two agree.
- **Demo simplifications:** manual trigger instead of a Power Apps form; single
  approver with no timeout or cancellation branch; the FastAPI service has no
  authentication and `PATCH` does not enforce lifecycle transitions; the Power
  BI dashboard is not built; the AS-IS and future-vision maps have no `.drawio`
  sources; `DemoCases.desktop` uses a machine-specific absolute path.

## Documentation

- [`docs/setup-power-automate.md`](docs/setup-power-automate.md) — workbook
  schema, flow steps, permissions and known issues.
- [`docs/kpi-definitions.md`](docs/kpi-definitions.md) — KPI formulas and SLA
  rules.
- [`docs/flow-python-mapping.md`](docs/flow-python-mapping.md) — Power Automate
  step ↔ Python mapping.
- [`docs/triage-cross-check.md`](docs/triage-cross-check.md) — 29 reference
  cases and expected differences.
- [`docs/evidence/README.md`](docs/evidence/README.md) — screenshot list and
  capture rules.

---

Gary Raubenheimer · `raubenheimergary@gmail.com`

*AI disclosure: AI tools were used to help create this project, including
code, documentation and diagrams, with human review and testing.*
