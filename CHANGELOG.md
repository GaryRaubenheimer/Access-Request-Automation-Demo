# Changelog

## 2026-12-20

- Documented the Excel Online (Business) 429 throttling known issue on the
  scheduled revocation flow: the 08:00 SAST run failed on `List rows present in
  a table` after retries while manual resubmit succeeded. Recorded the off-peak
  06:00 SAST schedule workaround and the Office Script/SharePoint list fixes in
  README limitations and the Power Automate setup guide.
- Rewrote README for a slimmer GitHub layout: expanded the business-problem
  description, added a demo-video placeholder, explained the P1–P4 priority
  bands, renamed the scope section to Production targets, trimmed Evidence to
  three images (02, 06, 11), removed the Author heading and added an AI
  disclosure.
- Added manual-install and Docker tutorials to the README QA harness section
  (venv setup, tests, seed data, API run, Docker Compose health/logs/stop).
- Redacted `docs/evidence/11-requests-row-revoked.png` to show generic
  `Demo Requester` details instead of personal name/email data.
- Removed `docs/demo-video-plan.md` and `docs/demo-script.md` from the public
  repo and gitignored them (local copies retained for video prep).
- Corrected routing parity notes in `docs/triage-cross-check.md`, updated the
  revocation time to 06:00 SAST in `docs/kpi-definitions.md` and the
  implemented process map, and refreshed evidence README embed flags.

## 2026-12-19

- Added `app/demo_cases.py`, a demo-case generator that emits copy-paste
  Power Automate trigger inputs and expected triage results.
- Added `run_demo_cases.sh` and `DemoCases.desktop` for one-click use on Linux.
- Added `tests/test_demo_cases.py`; the suite now has 100 tests.
- Added the current 8-part video flow in `docs/demo-video-plan.md`, including
  how impact, urgency, the priority matrix and routing work.
- Pinned `requirements.txt` and removed the unused `pandas` dependency.
- Cleaned up for public GitHub: removed build caches and the internal TODO,
  and gitignored local-only notes.

## 2026-12-18

- Updated Power Automate approval flow; added `ActiveAccess` table for current
  grants and a daily revocation flow that removes due access rows and marks
  `Requests` as revoked.
- Corrected triage matrix output for impact 4.
- Reworked README for CV/demo presentation with explicit implemented versus
  future scope, embedded evidence, and reference-harness context.
- Added Graphviz implemented process map (`docs/process-map.implemented.dot`
  and PNG); moved the original TO-BE map to `docs/future-vision.png`.
- Added demo walkthrough script, interview story/Q&A, Power Automate setup
  guide, and evidence screenshot checklist.
- Removed outdated screenshots that contained personal account information
  and the blank live check sheet from the triage cross-check doc.
- Updated `Dockerfile` to copy `config/` into the image and added
  `.dockerignore`.

## 2026-12-17

- Added revocation rule: daily cleanup of granted requests where
  `revoke_by <= today` (SAST).
- Added `app/revocation.py` with due, overdue and sweep functions.
- Added `POST /requests/revoke-due` to the FastAPI service.
- Added `tests/test_revocation.py`.
- Added `requester_email` to schema, SQLite table, API payload/response, seed
  data and tests; updated docs.
- Fixed `app/seed.py` so granted rows no longer carry `revoked_at`; revoked
  rows are marked `revoked` with coherent timestamps. Regenerated
  `data/seed_requests.csv`.
- Added `tests/test_seed.py` for lifecycle invariants and CSV/generator parity.
- Added triage cross-check cases and sheet:
  `tests/data/triage_cases.csv`, `tests/test_triage_cases.py`,
  `docs/triage-cross-check.md`.
- Documented Power Automate/Python mapping in `docs/flow-python-mapping.md`.
- Removed unused SLA YAML keys; SLA targets remain in `config/sla.yaml`.
- Removed old audit plan file and refreshed README/docs for a generic demo.

## 2026-12-16

- Built Power Automate access request approval flow: manual trigger, triage,
  routing, Excel request log, manager approval, grant/reject email and status
  update.

## 2026-12-14

- Added triage and routing Compose steps to the Power Automate flow.

## 2026-12-08

- Added request schema, triage rules, SLA clock, deterministic seed data and
  SQLite request API.
