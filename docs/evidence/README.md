# Demo evidence screenshots

This folder holds the screenshots used in the README and demo walkthrough. All
captures use generic demo data; personal details and account headers are
cropped or redacted.

## Capture rules

- Use generic demo data only (`Demo Requester`, `demo.requester@example.com`,
  `Demo Manager`, `IT Demo`).
- Crop or redact any full name, email address, account header, or personal
  identifier.
- Crop out email disclaimers and signatures.
- Remove the "Images and scripts have been blocked" banner by clicking
  **Show content**, or crop the banner out.
- Use `Demo Manager` for the manager field, not a placeholder like
  `manager: your email`.
- Prefer clean light-mode captures where possible.
- Do not show a live mailbox header; use a blur/mask overlay or show cropped
  screenshots instead.

## Required files

| File | What it proves | Embedded in README |
|---|---|---|
| `01-request-email.png` | Request details received by the approval flow | No |
| `02-approval-flow-designer.png` | Full approval flow, including the access-register add-row step | Yes |
| `03-requests-row-pending.png` | New request logged as `pending` | No |
| `04-approval-email.png` | Approval request / adaptive card | No |
| `05-approved-run.png` | Successful approval branch run history | No |
| `06-active-access-row.png` | `ActiveAccess` row created on grant | Yes |
| `07-requests-row-granted.png` | Request status updated after approval | No |
| `08-revocation-flow-designer.png` | Daily revocation flow configuration | No |
| `09-revocation-run.png` | Successful revocation run history | No |
| `10-active-access-after-revocation.png` | Due `ActiveAccess` row removed | No |
| `11-requests-row-revoked.png` | Matching `Requests` row marked `revoked` | Yes |
| `12-revocation-email.png` | Revocation notification email | No |
| `13-rejected-run.png` | Rejection branch run history | No |
| `14-rejected-email.png` | Rejection notification email | No |

Optional supporting capture: `active-access-before-revocation.png` shows the
`ActiveAccess` rows before the revocation sweep.

The README embeds three evidence images: `02`, `06` and `11`.

## Current status

- Captured and redacted: `01`–`14`.

If any image is re-captured, follow the rules above so no personal or account
details are exposed.
