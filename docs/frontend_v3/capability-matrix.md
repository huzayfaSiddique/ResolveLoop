# V3 capability inventory

Baseline: `b828809`, branch `phase/12-frontend-v3`. Existing HTML views and POST/Redirect/GET are authoritative. No JSON or fragment response contract exists. Rendering source is `issues/views.py`, `accounts/views.py`, and their templates; mutation and permission modules remain unchanged.

| Capability | Named route / view | Scope and current UI | V3 coverage |
|---|---|---|---|
| Signup/login/logout | accounts:signup/login/logout | Reporter signup; POST logout; next preserved | FE-01/10 shell |
| Public explanation | issues:home/about | Public templates; oversized editorial hierarchy | FE-01/10 |
| Report + attachments | issue_create / IssueCreateView | ModelForm; private default; safe optional image/PDF | FE-09 |
| Duplicate prevention | issue_create | Existing POST suggestion then explicit join/continue | FE-09 |
| Edit/delete | issue_edit/issue_delete | Ownership/state guards; deletion superuser-only | FE-04 real page actions |
| Community/my/joined | issue_list/my_reports/affected_issues | Scoped search and pagination | FE-02/10 |
| Vote/unvote | issue_vote | POST; visible active non-owner only | FE-07 |
| Parent detail | issue_detail | Scoped queryset; own/internal progress separated | FE-03/04/05 |
| Protected uploads | evidence | FileResponse with object scope, no public URL | Preserve checked links |
| Admin board/manual route | admin_dashboard/issue_route | Existing priority queue only active states; route formset | FE-02/04 |
| AI suggestions | admin_dashboard/issue_route | Saved independent scores; no inference on read | FE-06 |
| Manager board | manager_dashboard | Own department orders; valid filters/pagination | FE-02/10 |
| Acknowledge/severity | workorder_acknowledge | Manager POST with audit and validation | FE-04/10 normal form |
| Assign/reassign/deadline | workorder_assign | Manager chooses eligible worker | FE-04/10 normal form |
| Worker start/complete | worker_dashboard/workorder_start/workorder_complete | Own order only; completion remarks required | FE-03/04/10 |
| Department request/review | workorder_request/request_review | Manager requests; admin reviews | FE-05 real links/forms |
| Verify/reject | issue_verify | Original reporter; all required work complete | FE-03/04/10 |
| Explicit rework | issue_rework | Existing permitted manager/admin path | FE-02/04/05 |
| Audit history | IssueUpdate records | No existing parent history UI; comments need strict scope | FE-08 safe summaries |
| Priority | calculate_priority / current dashboards | Deterministic points; no JS business policy | FE-07 |
| Exceptions/analytics | analytics and role dashboards | Scoped page-load counts; no writes | FE-12 |

## Reproducible baseline findings

Baseline browser screenshots: `/tmp/resolveloop-v3-evidence/baseline-{admin,manager,worker,reporter}.png` using isolated synthetic DB. Admin page takes over 5000px height, action list starts below first screen; no status board, inspector or graph. Worker empty sections occupy most first screen. Role pages use oversized headlines and small dense queue metadata. Detail contains linear stages but no reusable categorical loop. No new endpoints are needed: inspectors can embed the existing same-origin authorized HTML detail in a dialog; complex forms retain native submission. Timeline must add safe server-scoped presentation summaries rather than expose whole records.

## Verification baseline

Parent ran check, migration consistency and full suite: 136 tests passed. Browser role sign-ins and rendered baseline captures succeeded. Existing checks remain historical evidence, not proof of V3 implementation.
