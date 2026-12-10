# ResolveLoop — Shared implementation contract

**Product:** ResolveLoop | **Tagline:** Issues In. Solutions Out. | **Repository / project root:** `resolveloop` | **Issue references:** `RL-0001` (primary-key based).

Read this before implementing any phase. It fixes shared names and policies so separate contributors do not implement different versions of the same feature. See the included V3.1 plan for product requirements.

## Architecture and paths

`config/` project settings, root URLs; `accounts/` UserProfile, role/profile helpers, signup, auth and configuration admin; `issues/` all other custom models, forms, views, URLs and admin. `issues/workflow.py` owns mutations; `issues/intelligence.py` owns read-only duplicate/scoring/monitoring functions; `issues/ai_utils.py` owns classifier adapter. `issues/access.py` (a small additional helper file to avoid duplicated object permissions) owns issue/order/evidence query scopes. Use `templates/base.html`, `templates/partials/{navbar,sidebar,messages,pagination}.html`, app-namespaced templates and `static/css/style.css`. No separate frontend or API. Use built-in Django User (`settings.AUTH_USER_MODEL` in FKs). All roles are mutually exclusive for demo, Super Admin is superuser, other roles are Groups named `Reporter`, `Department Manager`, `Worker`. No reliance on `is_staff` for operational permissions.

## Status values and source of truth

Issue: `pending_review`, `open`, `in_progress`, `awaiting_verification`, `reopened`, `closed`.
WorkOrder: `pending_assignment`, `assigned`, `in_progress`, `completed`, `cancelled`.
Routing: `manual_review`, `manual`, `ai_direct`. Request type: `transfer`, `collaboration`, `capacity`; request state: `pending`, `approved`, `rejected` (blank for ordinary events). Severity: `low`, `medium`, `high`, `critical`.

WorkOrder owns department, assigned worker and attempt timestamps. Issue owns reporter, visibility, severity, overall status and votes. No duplicate authoritative assigned worker/department fields on Issue. Category is descriptive and optional, not a routing instruction. Multiple work orders may exist in a single department. A pending-review issue has zero non-cancelled work orders (cancelled historical orders may remain); a routed issue has one or more non-cancelled orders. All ordinary transitions use POST/CSRF, PRG, validation, scoped access and audit event. A repeat POST must not create duplicate orders or overwrite completion times. Use `transaction.atomic()` for multi-record mutations and recheck current state in transaction. SQLite local demo does not guarantee robust multi-user concurrency; don't claim production-grade locking. A stale/illegal action returns a safe error and leaves state unchanged.

## Object access

| Object | Reporter or ordinary member | Worker | Manager | Super Admin |
|---|---|---|---|---|
| Community list and summary | Organization-visible only | Same | Same | All via separate admin list |
| Own report | Full reporter view | Same | Same | All |
| Private issue owned by another | None | Only if assigned an applicable order | Only if department has an applicable order | All |
| Work order detail | Own parent's limited progress/evidence view only | Own assigned orders | Own department orders | All |
| Internal audit/request notes | None, show only public status events | Necessary own work only | Relevant department only | All |
| Evidence | Own issue or organization-visible report evidence; resolution evidence only own report or relevant authorized staff | Relevant assigned orders and report evidence | Relevant department and report evidence | All |

A community issue does not authorize accessing internal work-order detail or evidence. Operational access comes from current non-cancelled orders (and completed orders still relevant to the issue), not old cancelled assignments. Super Admin never starts/completes a worker's task. Original reporter cannot be assigned any order on own issue, nor verify their own performed work. Operational users also have ordinary reporter privileges, but no privilege is inferred from ownership beyond reporter actions. Profile missing/invalid role → deny operational access, notify admin to fix. Unauthorized object lookup returns 404; valid object but forbidden action returns 403 or a clearly documented equivalent. Inactive users cannot authenticate/assign. Private records never appear in public suggestions, counts or templates for unauthorized users. Do not expose worker names/contact details or internal notes on community board.

## Named URLs

Use namespaces `accounts` and `issues`; include issues URLs at root so prefixes below are exact. `config/urls.py` includes admin and accounts at `accounts/`. Auth login/logout are built-in views, logout POST. Use `reverse`, `reverse_lazy`, `{% url %}`. All action endpoints GET only for displaying forms, POST for mutations.

| Path | Name | Phase |
|---|---|---|
| `/` | `issues:home` | 01 |
| `/about/` | `issues:about` | 01 |
| `/accounts/signup/` | `accounts:signup` | 03 |
| `/accounts/login/`, `/accounts/logout/` | `accounts:login`, `accounts:logout` | 03 |
| `/dashboard/` | `issues:dashboard` | 03 |
| `/issues/` | `issues:issue_list` | 04 |
| `/issues/new/` | `issues:issue_create` | 04 |
| `/issues/my/`, `/issues/affected/` | `issues:my_reports`, `issues:affected_issues` | 04 |
| `/issues/<int:pk>/` | `issues:issue_detail` | 04 |
| `/issues/<int:pk>/edit/`, `/issues/<int:pk>/delete/` | `issues:issue_edit`, `issues:issue_delete` | 04 |
| `/issues/<int:pk>/vote/` | `issues:issue_vote` | 04 |
| `/evidence/<str:kind>/<int:pk>/` | `issues:evidence` | 04–05 |
| `/management/`, `/department/`, `/worker/` | `issues:admin_dashboard`, `issues:manager_dashboard`, `issues:worker_dashboard` | 03 placeholders; 05 real |
| `/issues/<int:pk>/route/` | `issues:issue_route` | 05–06 |
| `/issues/<int:pk>/verify/` | `issues:issue_verify` | 05 |
| `/issues/<int:pk>/rework/` | `issues:issue_rework` | 05–06 |
| `/work-orders/<int:pk>/` | `issues:workorder_detail` | 05 |
| `/work-orders/<int:pk>/acknowledge/` | `issues:workorder_acknowledge` | 05 |
| `/work-orders/<int:pk>/assign/` | `issues:workorder_assign` | 05 |
| `/work-orders/<int:pk>/start/` | `issues:workorder_start` | 05 |
| `/work-orders/<int:pk>/complete/` | `issues:workorder_complete` | 05 |
| `/work-orders/<int:pk>/request/` | `issues:workorder_request` | 06 |
| `/requests/<int:pk>/review/` | `issues:request_review` | 06 |
| `/analytics/` | `issues:analytics` | 09 |
| `/admin/` | Django admin | 02 |

## Function contracts

Use these names, or document an equivalent only if necessary. Keep forms responsible for input validation, views for request/response and role dispatch, workflow functions for business invariants and writes. Mutation helpers take actor plus validated arguments, recheck permission/state and return updated record or raise a controlled ValidationError/PermissionDenied. Do not swallow unexpected coding errors.

- `role_of(user)`, `department_of(user)` in accounts helpers; `visible_issues(user)`, `accessible_orders(user)`, `can_view_evidence(user, kind, obj)` in access.py. Keep community queryset separate from operational detail scope.
- `log_event(issue, actor, action, work_order=None, comment='', ...)`: append IssueUpdate; system actor None allowed; no secret/raw classifier text in public event.
- `create_work_orders(actor, issue, specs, routing_method='manual')`: admin or internal verified AI direct branch only; specs = list of department/task-description pairs; initial route only pending_review; collaboration uses separate request handler. Validate all specs before write. No public endpoint accepts a system actor or ai_direct value.
- `acknowledge_order(actor, order, severity=None, reason='')`; `assign_worker(actor, order, worker, deadline, reason='')`; `start_order(actor, order)`; `complete_order(actor, order, remarks, photo=None)`; `sync_issue_status(issue, *, rework=False)`: preserve closed/reopened guard, return derived issue status after actual mutation, set verification timestamp only on entry, clear when leaving.
- `verify_issue(actor, issue, accepted, reason='')`; `plan_rework(actor, issue, orders, reason)`; `request_department_change(actor, order, request_type, reason, target_department=None)`; `review_department_request(actor, request, approved, reason, ...)`.
- `classify_departments(text, active_departments)`: returns validated independent scores and model identifier or controlled failure; no DB writes. `decide_routing(result, issue, eligible_departments, enabled)` returns decision/reason, no mutations. View/service saves report first and applies decision once.
- `find_duplicates(user, title, description, location, asset_identifier='')`: at most three safe candidates; `calculate_priority(severity, affected_count, created_at, now)` returns score, label and override (pure); `get_exceptions(user, now)` and `get_dashboard_counts(user, now)` read-only.

## Status synchronization order

1. If parent closed, refuse operational writes; don't reopen via sync. If parent reopened, require explicit rework plan; no implicit reset to verification.
2. Get non-cancelled work orders and pending request records. Zero required orders → pending_review. A pending request prevents awaiting_verification; use open/in_progress according to work begun, including completed work.
3. If all required orders complete and no pending request, set awaiting_verification and timestamp only on transition into it.
4. If any required order in_progress or completed, parent in_progress; otherwise open. Work order assignment alone does not imply started.
5. Reporter acceptance checks all guards again and sets closed_at. Rejection sets reopened, logs reason. Authorized rework resets selected orders only, retains prior event evidence and clears current-attempt timestamps/assignment/deadline as required, then syncs explicitly. Prior closed reports never reopen for later recurrence.

## Fixed policy constants

- Max file 5 MiB = 5 * 1024 * 1024 bytes; valid JPG/JPEG/PNG, PDF signature and extension checks; actual image validation via Pillow. Use private storage via checked FileResponse, no DEBUG media URL. PDFs as downloads. No malware scanning claim.
- Duplicate threshold 0.70, maximum 3 suggestions, normalized matching location, different nonblank asset IDs never considered same asset. Visible active issues only (open/pending_review/in_progress/reopened); exclude awaiting verification and closed from actionable join suggestions. User may continue with new issue.
- Impact = min(1 + distinct non-owner voters, 30). Score = severity 10/25/40/50 + impact + min(4 × nonnegative completed days since creation,20). Bands 0–34 low, 35–59 medium, 60–79 high, 80–100 critical. Critical severity or pending reported critical safety flag first; remaining rank by raw score descending, age (oldest), ID. All orders inherit parent score. No automatic scheduling.
- Cloudflare Workers AI `@cf/cloudflare/clef-flash` independent `noul` questions. Send only organization-visible, noncritical issue title/description and department names/responsibilities; private and reporter-marked critical reports go directly to Super Admin review without hosted inference. Require valid response and safety score < .50; `none_unclear` must be below the top department. Department threshold >= .85, margin >= .20 (single configured department uses zero as missing runner-up), fewer than two departments >= .65, active department and active manager, and auto-routing enabled after the integrated evaluation gate. Otherwise manual. One provisional order only; no automatic splitting. Disable automatic routing initially. External provider use requires non-sensitive demo data; visible free text can still contain sensitive details.
- Exception thresholds: review 2h, acknowledgement 2h after route, assignment 4h after acknowledgement, start 4h after assignment, deadline passed, pending transfer/collaboration/capacity, reopened, verification 48h. Flags on page load only, critical safety immediate human attention (not emergency service). Use timezone-aware datetimes, explicit now for tests. No auto-closure.

## Testing contract

Use Django TestCase, Client and temporary MEDIA_ROOT in tests. Use named URLs and fixtures/factories in Python without adding a dependency. Test role, object scope, GET non-mutation, invalid input, duplicate POST, audit and timestamps. Use `Client(enforce_csrf_checks=True)` for representative CSRF tests. AI tests patch adapter, never download model in normal unit tests. Test real inference separately and report actual results. Never commit actual keys or private media. See phase 10 for end-to-end matrix.
