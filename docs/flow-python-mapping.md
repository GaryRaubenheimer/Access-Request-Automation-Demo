# Power Automate / Python mapping

> The Power Automate flows are the primary deliverable. The Python service is
> a supporting QA/reference harness used to make the rules executable and
> testable; it is not the production deployment.

| Power Automate step | Python equivalent |
|---------------------|-------------------|
| Manual trigger (including requester email) / request submission | `POST /requests` with `RequestCreate` |
| `InferImpact` / `InferUrgency` | `app.triage.infer_impact_urgency()` |
| `Triage` | `app.triage.priority_matrix()` |
| `Routing - Owner` / `Routing - Team` | `app.triage.route_owner()` and `config/routing.yaml` |
| Add row to `Requests` (`pending`) | SQLite insert in `app.main.create_request()` |
| Approval outcome - approve/reject | `PATCH /requests/{id}` |
| Add row to `ActiveAccess` on approve (includes requester email) | Represented by `status = granted` and `granted_at` |
| Revocation flow: select `ActiveAccess` rows with `revoke_by <= today` (SAST) | `app.revocation.is_due_for_revocation()` |
| Revocation flow: delete `ActiveAccess` row, update `Requests` to `revoked` with `revoked_at` | `POST /requests/revoke-due` / `app.revocation.revoke_due_requests()` |
| KPI 4: overdue access (`status = granted` and `revoke_by < today`) | `app.revocation.overdue_access_count()` |
