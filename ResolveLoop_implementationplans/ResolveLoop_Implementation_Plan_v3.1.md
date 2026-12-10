# ResolveLoop — Implementation Plan & Phase-by-Phase Roadmap

**Product:** ResolveLoop | **Tagline:** Issues In. Solutions Out. | **Repository / project root:** `resolveloop` | **Issue references:** `RL-0001` (primary-key based).

**Version:** 3.1 — MVP design decisions locked for development
**Project:** AI-Assisted Issue Routing, Cross-Department Coordination & Escalation Management System
**Target:** A working, explainable Django semester project, demonstrated with one university but configurable for other organizations.
**Status:** Proposed implementation plan, not implemented or tested. This supersedes the earlier proposal wherever the scope differs.

## 1. Scope freeze

Four differentiators:

1. Intelligent hybrid department routing: AI suggests departments; a Python policy routes clear cases to the manager and exceptions to the Super Admin.
2. Community-driven dynamic priority: duplicate suggestions, one affected-user vote per account and explainable priority scores.
3. Cross-department collaborative resolution: one parent issue, one or more work orders, independent completion and reporter verification.
4. Exception and escalation management: dashboard-based detection of stalled or overdue work, transfer and collaboration requests.

Core functionality: authentication, roles, configurable departments and categories, issue CRUD, manual worker assignment, work order status transitions, optional evidence, activity history, search, filters, pagination and basic analytics. No automated worker ranking or assignment, AI repair advice, historical solution retrieval, automatic task dependencies, background scheduler, real-time chat, REST API, React or multi-tenant SaaS.

## 2. System architecture

```mermaid
flowchart TD
    A[Reporter fills issue form] --> B[Validate and find possible duplicates]
    B --> C{Same incident?}
    C -->|Yes| D[Join existing issue once]
    C -->|No or different incident| E[Save new parent issue]
    E --> F[AI department classifier]
    F --> G{Routing policy}
    G -->|One clear active department| H[Create one work order]
    G -->|Uncertain, multiple, failure| I[Super Admin review]
    I --> J[Manually create one or more work orders]
    H --> K[Department manager inbox]
    J --> K
    K --> L[Manager confirms severity and assigns worker]
    L --> M[Worker starts work]
    M --> N[Worker completes with remarks and optional evidence]
    N --> O{All required orders complete and no open requests?}
    O -->|No| P[Parent remains unresolved]
    O -->|Yes| Q[Awaiting reporter verification]
    Q -->|Accept| R[Closed]
    Q -->|Reject with reason| S[Reopened]
    S --> T[Manager or Admin reviews and reopens selected orders]
    T --> K
    K -->|Wrong department or collaboration needed| I
    U[Dynamic priority calculation] -.-> K
    U -.-> I
    V[Exception monitoring on page load] -.-> I
    V -.-> K
```

All code runs in one Django project, with two apps. No separate AI service needs to be developed. The approved classifier is Cloudflare Workers AI `@cf/cloudflare/clef-flash`, accessed through a small adapter using independent `noul` questions. The database and manual workflows remain authoritative. This provider selection supersedes the original BART proposal; historic BART experiment records remain available as historical evidence.

### Roles and access

| Role | Access and actions |
|---|---|
| Reporter | Submit reports, view own and organization-visible issues, join active visible issues, verify own completed reports, reopen with reason. |
| Worker | All ordinary reporter capabilities plus view own assigned work orders, start and complete them. |
| Department Manager | Ordinary reporter capabilities plus view work orders for own department, acknowledge, manually assign/reassign eligible workers, confirm severity, set deadlines, request transfer/collaboration. |
| Super Admin | Organization-wide oversight, configure accounts/departments/categories, route exceptions, create work orders, approve/reject requests, coordinate reopened multi-department cases and monitor all issues. |

Use Django User and Groups (`Reporter`, `Department Manager`, `Worker`); Super Admin is a Django superuser. One operational role per account for the MVP. Managers and workers each belong to one department; a department may have more than one manager. A manager/worker never sees restricted records just because they know the URL. Nobody can verify a resolution they personally performed. Prevent assigning the original reporter to any work order on their own issue. Only the original reporter can verify; there is no delegated verification in the MVP. Public signup (demo only) creates Reporter accounts; privileged roles are created by Super Admin. No role/department field is accepted from public signup.

## 3. Database design: six custom models

| Model | Fields / relationships (proposed) |
|---|---|
| `Department` | name (unique), description/responsibilities, is_active |
| `UserProfile` | user (OneToOne with built-in User), department (nullable FK), is_available (manual availability flag) |
| `Category` | name, description, department (nullable FK for general categories), is_active |
| `Issue` | title, description, location, optional asset_identifier, category (nullable FK), created_by (FK), severity (choices, provisional until reviewed), severity_confirmed (Boolean), is_visible (organization-visible flag), photo (optional), attachment (optional PDF), affected_users (M2M User), status, routing_method, classifier_result (text or JSON), created_at, updated_at, closed_at |
| `WorkOrder` | issue (FK, related_name=`work_orders`), department (FK), assigned_to (nullable FK User), task_description, status, routed_at, acknowledged_at, assigned_at, started_at, completed_at, deadline (nullable), resolution_remarks, optional resolution_photo |
| `IssueUpdate` | issue (FK), work_order (nullable FK), actor (nullable FK User for system events), action (choices), comment, previous_status/new_status, created_at; optional retained evidence reference for completion/rework history; request_type (transfer/collaboration/capacity), request_state (pending/approved/rejected), requested_department (nullable FK) for transfer/collaboration events |

`IssueUpdate` doubles as the audit trail and simple request record. Pending requests are updated to approved/rejected by the admin and a separate decision event is appended. This avoids a seventh custom model; it is a deliberate MVP simplification. All ordinary history records are read-only to application users. AI output is advisory and must be validated before use. JSONField, if chosen, is a small extension beyond the main lecture examples; a TextField with JSON serialization is also sufficient. Use `settings.AUTH_USER_MODEL` for user relations.

- Department-to-work-order and issue-to-work-order: one-to-many using ForeignKey. Department-to-profile: one-to-many. User-to-profile: one-to-one. Issue-to-affected-users: many-to-many.
- Preserve operational records: `PROTECT` departments with dependent records; deactivate departments/accounts instead of deleting them. Use `SET_NULL` for nullable assignment/history references as appropriate. Do not silently strand active work on deactivation; admin reassigns/routes first. `CASCADE` for issue children only if an explicitly permitted issue deletion is performed.
- No independent worker-assignment field on parent Issue; WorkOrder is the source of truth. No separate priority, vote, analytics or AI-agent model.
- Use stable reference labels based on primary key, e.g. `RL-0042` and `WO-0017`. No need for a bespoke ID generator.

### Status rules

Parent statuses: `pending_review`, `open`, `in_progress`, `awaiting_verification`, `reopened`, `closed`.

Work order statuses: `pending_assignment`, `assigned`, `in_progress`, `completed`, `cancelled`.

| Event | Required result |
|---|---|
| New issue saved | `pending_review` until a valid work order exists |
| One or more work orders created | `open`, unless active work already started |
| Manager assigns worker | Work order `assigned`; parent still open unless work has started |
| Worker starts | Work order `in_progress`; parent `in_progress` |
| Worker completes | Work order `completed`; parent remains unresolved if any required work is outstanding |
| All non-cancelled orders complete, at least one exists, no pending transfer/collaboration/capacity request | Parent `awaiting_verification` |
| Original reporter accepts | Parent `closed`; set `closed_at` |
| Reporter rejects with reason | Parent `reopened`; review required before new verification |
| Authorized manager/admin decides rework | Reset selected order(s) to pending assignment or create new orders; preserve old attempt in history; parent `open`/`in_progress` |

Do not automatically change a closed or reopened issue through an unrelated update. When all work orders are cancelled, return to administrative review, not verification. Reopening after failed verification differs from a later recurrence after successful closure: create a new report for the latter. Completed work orders may remain complete when another order needs rework. No work order can start without assignment; no completion before start; no new work order on a closed parent. Cancelled orders are excluded from completion and progress counts. Only admin can cancel or replace required orders, with a recorded reason. An open request prevents final verification; resolve it first. Use a small explicit transition helper and transaction.atomic for multi-record updates (extension beyond core lecture material), not signals or hidden status changes. Recheck authorization and current state server-side on every POST.

## 4. Project layout

```text
resolveloop/
  manage.py
  requirements.txt
  README.md
  .env.example
  .gitignore
  config/
    settings.py
    urls.py
    asgi.py
    wsgi.py
  accounts/
    models.py          # UserProfile
    forms.py
    views.py
    urls.py
    admin.py
    tests.py
    templates/accounts/
      signup.html
  issues/
    models.py          # Department, Category, Issue, WorkOrder, IssueUpdate
    forms.py
    views.py
    urls.py
    admin.py
    workflow.py        # shared state transitions and audit helpers
    intelligence.py    # duplicate, priority and exception rules
    ai_utils.py        # provider adapter and classification validation
    tests.py
    management/commands/
      seed_demo.py     # optional repeatable demo data command
    templates/issues/
      dashboard.html
      issue_list.html
      issue_detail.html
      issue_form.html
      issue_confirm_delete.html
      my_reports.html
      admin_dashboard.html
      manager_dashboard.html
      worker_dashboard.html
      routing_form.html
      workorder_detail.html
      assignment_form.html
      completion_form.html
      verification_form.html
      request_form.html
      analytics.html
  templates/
    base.html
    registration/login.html
    partials/navbar.html
    partials/sidebar.html
    partials/messages.html
    partials/pagination.html
  static/css/style.css
  static/images/
  media/
```

Avoid a circular model import: use a string FK such as `issues.Department` in UserProfile. Store secrets in environment variables (read using `os.environ`); `.env.example` contains names only, never a real key. A `.env` file needs to be sourced or explicitly loaded if used. Never commit actual keys, media, local database or virtual environment. Keep business logic in plain functions. Add no extra abstraction unless necessary.

## 5. Phase plan

### Phase 1 — Project foundation (45–60 min)

**Course:** Lab 01 and Lecture 02.

- Create the virtual environment and install Django 5.2 LTS and Pillow. Start project `config` and apps `accounts`, `issues`; register apps and configure SQLite.
- Configure project/app URL routing and namespaces. Build a simple FBV and TemplateView. Create `base.html`, navbar, sidebar, messages partial, static CSS and shared layout; use template inheritance, `include`, DTL variables/loops/conditions, named URLs.
- Run initial migrations and development server. Save pinned working dependencies after setup; no credentials in the repo.

**Acceptance:** Home page renders; CSS loads; app URLs resolve; `python manage.py check` succeeds. Commit `phase-01-foundation`.

### Phase 2 — Models, migrations and admin (1.5–2 h)

**Course:** Lecture 03; OneToOne and ManyToMany are reference relationships extended here.

- Create all six custom models and choices; use optional fields where appropriate; `__str__`, Meta ordering, related_name, field validation. Register each model in admin; add list_display, list_filter, search_fields, ordering and list_per_page. Configure active departments and categories.
- Run makemigrations, migrate, showmigrations; inspect a migration using sqlmigrate. Use shell to create a sample issue, two work orders and affected users. Verify reverse FK access and ORM filters/count/exists/order_by.
- Configure media fields now, but finish the browser upload workflow in Phase 4.

**Acceptance:** Database can represent both single and multi-department work without schema changes; duplicate M2M membership does not increase count; admin displays records; migrations work on a fresh database. Commit `phase-02-models`.

### Phase 3 — Authentication and organization setup (1.5–2 h)

**Course:** Lecture 05, with Lecture 06 mixins.

- Built-in UserCreationForm, login/logout URLs and POST logout, messages, role-based landing via `/dashboard/`. Create groups and assign them through admin. Create UserProfile for signup and admin-created operational users; require a department for managers/workers. Use explicit profile creation, not implicit signals.
- Make admin configure departments, categories, users, group membership and availability using built-in Django admin. Seed demo accounts. Hide unavailable users from assignment candidates; validate roles, department and availability on POST.
- Protect views with login_required, LoginRequiredMixin and permission checks; scope get_queryset/get_object to authorized records. Keep security checks server-side, not only in the sidebar.

**Acceptance:** Each role reaches correct dashboard; signup cannot grant privileges; anonymous users are redirected; a manager cannot access another department's work order by changing its ID; worker cannot act on another worker's order. Commit `phase-03-auth`.

### Phase 4 — Reporter portal and community board (2–3 h)

**Course:** Lectures 02, 03, 04, 06 and 07.

- Build IssueForm (ModelForm): title, description, location, optional asset ID, category, reported severity, visibility, optional photo and PDF. Validate required text and reasonable upload limits (5 MiB each; JPG/JPEG/PNG for photos, PDF for documents). Set creator and status in server-side view; no user control of workflow fields. Provide manual routing state for now.
- Use CreateView, ListView, DetailView, UpdateView, DeleteView where appropriate, and FBVs for voting / simple actions. Search with a forms.Form and GET, icontains, category/status filters, pagination with preserved query parameters; render error messages and empty states. Use `form_valid`, `get_queryset`, `get_context_data`, `reverse_lazy`, `get_absolute_url` or named URL redirects.
- Community board: authenticated users see organization-visible issues, own private issues accessible separately. Managers/workers additionally see relevant assigned/department work; admin sees all. Public board must not expose private issue records, reporter contact information or internal request notes. Implement My Reports and Affected Issues. One user can join/unjoin an active visible issue through POST. Owner counts once and cannot vote on their own issue. Disable new votes on closed/awaiting-verification issues; freeze impact count at closure for reporting.
- Editing: owner may edit before routing while no work orders or unresolved requests exist. After assignment, no unrestricted edit to core report data; changes handled by admin with audit record. Admin-only DeleteView with POST confirmation for unassigned pending-review test records without operational history; retain live issue history. Use template forms with CSRF, PRG and messages.
- Media: multipart form, request.FILES for FBV, CBV automatic form binding, upload_to, guard optional .url, preview images/download PDF. For MVP use non-sensitive demonstration evidence only. Serve protected evidence through an authenticated view with object access checks (FileResponse is an extension); do not expose raw private media through DEBUG media URLs. Protected serving is mandatory for the planned MVP; no raw media URL routes for evidence, including in DEBUG. If protected serving is incomplete, disable uploads until fixed rather than exposing private files. Clean replaced/deleted files in supported workflows; do not assume model delete override handles bulk deletes/cascades. Image resizing optional.

**Acceptance:** Reporter can create without photo, upload valid evidence, edit eligible report, see own and visible list, paginate/search, upvote once/unvote, and cannot access unauthorized private reports or files. Invalid uploads rejected. Commit `phase-04-reporter`.

### Phase 5 — Core manual routing and resolution (3–4 h)

**Course:** Lectures 03–07: ORM, Forms, authorization, CBVs/FBVs, files.

- Admin review queue for pending issues. Admin selects active department and creates one work order manually with responsibility description. Implement department inbox and acknowledgement; manager confirms severity and deadline.
- Manager AssignmentForm restricts eligible users to active, available Worker accounts in same department (not the reporter). Show current assigned/in-progress count and availability; no automatic recommendation or worker ranking. Manager selects and reassigns manually. WorkOrder deadline is required on assignment and may be changed only by its manager or admin with a recorded reason; no automatic deadline extension.
- Worker dashboard shows only assigned work orders. POST start action records started_at; complete form requires remarks, optional photo, records completed_at. Guard every transition; repeat POST must not overwrite timestamps or duplicate history.
- Implement `workflow.py` helpers for create/assign/start/complete and `sync_issue_status`. Use audit events with actor, action, old/new state and timestamp. Reporter may verify only own parent issue when awaiting verification; reject requires reason. Ordinary single-department rework goes to manager; manager explicitly resets work order after review. Prevent worker verifying own work.

**Acceptance:** End-to-end manual report → admin routes → manager assigns → worker starts → worker completes → reporter accepts → closed. Rejection reopens and can be reworked. Worker cannot close parent directly. Test before adding any AI. Commit `phase-05-manual-workflow`.

### Phase 6 — Multi-department collaboration (2–3 h)

**Course:** Lecture 03 ForeignKey and QuerySets, Lecture 04 forms, Lecture 05 permissions.

- Extend the existing routing form: Super Admin selects one or multiple departments and writes one responsibility per work order; create rows in one transaction. Admin owns decomposition; not AI. Independent departments assign own workers.
- Display parent issue once on admin/reporter dashboards with child work order statuses, number completed/total and optional evidence. Department manager sees own work orders and overall status. No automatic parallel/safety-sensitive sequencing: managers coordinate real work manually.
- Implement manager request forms: wrong department (transfer) vs additional department (collaboration). Store pending request in IssueUpdate with reason and target department if known. Admin approve/reject, append decision event. On transfer, cancel the wrong work order and create replacement (preserve history); on collaboration, add an order without cancelling existing work; capacity request records a decision without changing department or creating orders. Only authorized admin can change departmental scope. Do not transfer merely because department is busy. For pending requests, parent cannot be verified until decision recorded. Admin reviews multi-department rejections and resets only relevant order(s).
- Completion test: all non-cancelled orders must be completed, at least one must exist, and no open requests. No duplicate work order from repeat submissions; use state checks/POST-redirect-get. If explicit concurrent action support is added, test transaction behavior; do not claim SQLite provides production-grade concurrency.

**Acceptance:** AC report split into Electrical and Mechanical; one completion leaves parent unresolved; both completed moves to awaiting verification; reporter closes. Test added collaboration, transfer preserving history, all-cancelled case, rejection of one branch and permission boundaries. Commit `phase-06-collaboration`.

### Phase 7 — AI classification and hybrid routing (1.5–3 h; provider access may add time)

**Extension beyond course:** external classifier API / pretrained inference.

- Use Cloudflare Workers AI `@cf/cloudflare/clef-flash` with independent `noul` questions; no second provider, local model stack or training. The standard-library adapter posts to the Workers AI run endpoint with a 10-second timeout and no automatic retries. Keep credentials in environment variables. Send only organization-visible, noncritical report title/description and department names/responsibilities; never send private or reporter-marked critical reports, identities, locations, evidence or attachments. Visible descriptions may still contain sensitive details, so use non-sensitive demo data and preserve manual review when external inference is not permitted. Model documentation: https://developers.cloudflare.com/workers-ai/models/clef-flash/ ; decision model behavior: https://developers.cloudflare.com/workers-ai/concepts/decision-models/ .
- Implement `classify_departments(text, active_departments)` in `issues/ai_utils.py`. Generate stable department-ID questions from active records, plus `none_unclear` and `critical_safety`; validate HTTP success, exact answer keys/types, department mapping and finite scores in [0,1]. `noul` scores are independent and are not normalized. Catch expected API errors as sanitized failure categories; never prevent the already-saved issue from manual processing.
- `decide_routing` is deterministic. Proposed starting policy for comparable independent scores: top score >= 0.85, runner-up gap >= 0.20, no other strong candidate (second < 0.65, including none/unclear), valid active department with active manager, no critical safety flag, and automatic routing enabled → create one provisional work order. Otherwise leave pending_review for admin. Adjust thresholds after model testing; scores are not calibrated probabilities. If usable scores are unavailable, use manual review for all AI suggestions. Critical reports flagged for immediate human attention; software is not an emergency service.
- Save classification result and routing method (`ai_direct` / `manual_review` / `manual`) in issue, log decision and reason. Manager can request correction; admin chooses exact work orders. Never allow AI to assign workers or autonomously split work. Recheck eligibility and state before creating any order. No double routing after refresh.
- Prepare 20 labeled sample complaints (10 clear, 4 ambiguous, 4 multi-department, 2 unrelated), plus invalid responses, inactive/managerless departments and critical overrides as separate tests. Automatic routing defaults OFF. Enable it only after zero incorrect automatic routes and at least 8 of 10 clear cases correctly auto-routed on the evaluation set; otherwise keep manual review, adjust rules and evaluate on a fresh set. These are prototype acceptance targets, not a statistical guarantee. Fake adapter results for unit tests only; distinguish mock/demo classification from real inference in UI.

**Acceptance:** One clear issue routes to IT inbox; ambiguous/multiple results go to admin; invalid label, timeout and missing key safely fall back; inactive or managerless department cannot be directly routed; no worker assigned by AI. Commit `phase-07-ai-routing`.

### Phase 8 — Duplicate detection and dynamic priority boards (1–1.5 h)

**Course:** Lecture 03 ORM, Lecture 04 forms, Lecture 06 list/context. Python similarity and scoring are extensions.

- `find_duplicates` compares normalized title/description with visible active issues filtered by location and asset ID (when present). Use difflib SequenceMatcher, starting threshold 0.70, and show up to 3 suggestions. Exclude closed issues and unauthorized records. If both asset IDs differ, don't suggest as same asset. No automatic merging or hard block; user confirms existing issue and votes, or submits new report. A two-step form review can resend text and require reselecting optional upload rather than storing uploads in session. Validate the form again on final POST. Prevent accidental duplicate creation on refresh with PRG; do not claim text similarity eliminates all duplicates.
- Priority score at parent level: severity points low 10 / medium 25 / high 40 / critical 50; impact = min(1 + distinct affected-user count, 30); age = min(max(whole days since original creation, 0) * 4, 20). Score 0–100. Thresholds low 0–34, medium 35–59, high 60–79, critical 80–100. Critical severity overrides numeric threshold and sorts first. Use manager/admin confirmed severity, reporter severity provisional until review; treat explicit safety reports as urgent pending human review. Manager may confirm or adjust severity for a single-department issue with reason logged; Super Admin controls severity for multi-department issues and reviews any critical safety flag before downgrading. Critical flagged reports remain urgent until that review. Scores are advisory and recalculated at dashboard load. All work orders inherit parent score.
- Super Admin ranks unresolved parent issues (show awaiting verification separately); managers rank only their active work orders. Sort critical override first, then score descending, then oldest first, stable ID as tie-breaker. No automatic worker assignment. Closed issues are excluded from active priority lists.

**Acceptance:** Same user cannot inflate vote count; join increases impact once; waiting raises score up to cap; critical low-impact issue sorts first; mismatched asset/location can be reported separately; no unauthorized issue in suggestions; parent score consistent across departments. Commit `phase-08-priority`.

### Phase 9 — Exception monitoring and analytics (1–2 h)

**Course:** Lecture 03 QuerySets, Lecture 02 context and templates. Time arithmetic is an extension.

- Compute exception queues on dashboard GET, without writing state or running background jobs. Starter policy (configurable constants): admin pending review > 2 hours, department unacknowledged > 2 hours from routing, acknowledged but unassigned > 4 hours from acknowledgement, assigned but not started > 4 hours from assignment, active order past deadline, unresolved transfer/collaboration/capacity request, reopened issue needing review, and awaiting reporter verification > 48 hours. The latter is a reminder flag only, never auto-closure. Use timezone-aware datetimes. Critical safety reports highlighted immediately. Example time thresholds are prototype defaults, not operational SLAs.
- Managers see own department queues; admin sees all exceptions and can coordinate. Overloaded department keeps ownership; manager logs a capacity request for admin intervention. Capacity requests use IssueUpdate and do not create or cancel an order; admin resolves the request with a recorded decision. No automatic reassignment to unrelated department. Explicit acknowledgement timestamp distinguishes unacknowledged from assignment delay. No notifications or emails required.
- Basic dashboard counts: total distinct issues, unresolved, awaiting verification, closed, open work orders, overdue, pending requests; department counts based on work orders or distinct issues with department involvement clearly labeled. Do not double count parent issues globally. Show resolution rate = closed / total * 100 (0-safe), and average completed work duration from started_at/completed_at pairs. Assignment delay = assigned_at minus routed_at (elapsed, not pure manager processing time). Closed parent resolution time = closed_at minus created_at. Skip missing timestamps; distinguish work-order duration vs overall elapsed time; rework resets current attempt timestamps and retains old events, so MVP averages describe latest attempt only. No advanced stage-by-stage bottleneck analytics required.
- Use ordinary tables, CSS bars and summary cards; charts optional. All stats calculated by ORM/Python, not fabricated or AI-generated.

**Acceptance:** Seed deliberately overdue/unassigned orders and pending requests; verify queue membership and scoped access; completed/cancelled orders excluded from overdue queue; no division by zero; multi-department totals correct. Commit `phase-09-monitoring`.

### Phase 10 — Testing, UI polish, demo and viva (2–3 h)

**Course:** consolidate all seven files. Automated Django tests and transaction handling are useful extensions beyond the core lecture examples.

- Build repeatable sample data: 3–4 departments (IT, Electrical, Mechanical, Facilities), one admin, managers/workers in each and two reporters. Example accounts only, no real personal data or sensitive media. Seed deterministic timestamps for exception scenarios.
- Use Django TestCase and Client for critical paths. Run `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py test`. Test fresh migrations and setup from README. No claim of production readiness; this is local demo.
- Refine responsive dashboard layout, empty states, form errors, status badges, accessibility labels, consistent navigation, pagination and screenshots for presentation. UI must work with plain server-rendered HTML; no mandatory JS framework.
- Prepare demo script and function-by-function viva notes. Record actual test results, known bugs, limitations and which optional features are incomplete. Commit `phase-10-demo` only after checks pass or explicitly document failing cases.

## 6. Proposed URL and view map

| URL | View approach | Role |
|---|---|---|
| `/` | TemplateView | Public |
| `/accounts/signup/`, `/accounts/login/`, `/accounts/logout/` | FBV signup + built-in auth views | Public / authenticated logout POST |
| `/dashboard/` | FBV role dispatch | All authenticated |
| `/issues/` | ListView with search/filter/pagination | Authenticated, scoped |
| `/issues/new/` | CreateView plus duplicate review | Authenticated |
| `/issues/my/`, `/issues/affected/` | ListView or FBV | Own records |
| `/issues/<pk>/` | DetailView | Authorized scope |
| `/issues/<pk>/edit/` | UpdateView | Owner before routing |
| `/issues/<pk>/delete/` | DeleteView | Super Admin, eligible test records |
| `/issues/<pk>/vote/` | FBV POST explicit join/unjoin action | Eligible authenticated members |
| `/issues/<pk>/route/` | FBV GET/POST routing form | Super Admin |
| `/issues/<pk>/verify/` | FBV GET/POST verification form | Original reporter, eligible state |
| `/work-orders/<pk>/` | DetailView | Admin, relevant manager/worker, own reporter limited view |
| `/work-orders/<pk>/acknowledge/` | FBV POST | Department manager |
| `/work-orders/<pk>/assign/` | FBV GET/POST AssignmentForm | Department manager |
| `/work-orders/<pk>/start/` | FBV POST | Assigned worker |
| `/work-orders/<pk>/complete/` | FBV GET/POST CompletionForm | Assigned worker |
| `/work-orders/<pk>/request/` | FBV GET/POST | Department manager |
| `/requests/<pk>/review/` | FBV GET/POST | Super Admin |
| `/issues/<pk>/rework/` | FBV GET/POST | Responsible manager for simple issue; admin for complex |
| `/management/` | FBV | Super Admin |
| `/department/` | FBV | Manager |
| `/worker/` | FBV | Worker |
| `/analytics/` | FBV | Admin / scoped manager |
| `/evidence/<kind>/<pk>/` | Authorized file-serving FBV | Authorized viewers only |
| `/admin/` | Django admin | Super Admin |

All state changes are POST with CSRF and explicit server-side checks; GET only reads/renders. Use named URLs and namespace. Form classes: IssueForm, SearchForm (forms.Form), RoutingForm, AssignmentForm, CompletionForm, VerificationForm, DepartmentRequestForm, RequestDecisionForm, ReworkForm. Scope form choices and revalidate on save. No unrestricted ModelForm `fields='__all__'` on user-editable workflow models.

## 7. Shared business functions

Keep functions small and document inputs, outputs, side effects and failure paths:

- `classify_departments`: validated model suggestions; no DB mutations.
- `decide_routing`: deterministic direct/manual decision and reason.
- `find_duplicates`: scoped suggestions only.
- `calculate_priority`: pure calculation of score and effective priority.
- `create_work_orders`, `acknowledge_order`, `assign_worker`, `start_order`, `complete_order`: explicit mutations with audit events.
- `sync_issue_status`: guarded parent state derived from required orders and pending requests.
- `request_department_change`, `review_department_request`, `verify_issue`, `plan_rework`: explicit workflow actions.
- `get_exceptions`, `get_dashboard_counts`: read-only calculations.

Prefer ordinary views, forms, ORM queries and clear conditionals to complex service/repository patterns. Use transaction.atomic for work order creation/completion/request decisions that change multiple records; ensure state is checked before mutation. Tests cover repeated and unauthorized submissions.

## 8. Two-day sequencing and team parallelism

| Day | Work | Exit condition |
|---|---|---|
| Day 1 | Phases 1–5 (approx. 9–12 h) | Complete manual single-department lifecycle; roles and reports work. |
| Day 2 | Phases 6–10 (approx. 8–13 h) | Collaboration, AI routing or explicit manual fallback, priority boards, exceptions, demo and tests. |

Total estimate: roughly 17–25 person-hours of focused implementation under favorable conditions, not elapsed delivery time or guarantee. Team size not specified; if working in parallel, one person owns schema/auth/workflow, another reporter/templates, another classifier/priority/analytics, and another testing/UI/docs if available. For fewer people, combine tracks. Agree models, status names and URLs before parallel coding. Keep one integration owner and use small Git commits. Do not let multiple contributors change migrations or status rules independently. Core workflow must work before dependent phases merge.

If behind schedule: preserve manual lifecycle, collaboration, authorization, optional uploads, basic priority, AI manual fallback and overdue queue. Defer decorative charts, detailed timing analytics, thumbnails/image resizing, advanced duplicate heuristics, cosmetic UI polish. Do not remove permission tests or final verification guards. If real classifier cannot be accessed, demonstrate manual routing and separately label mock classifier results; do not present a fake integration as working AI.

## 9. End-to-end acceptance checklist

- [ ] Fresh environment starts, migrates and loads styles.
- [ ] All four roles log in; public signup cannot self-promote.
- [ ] Unauthorized URL/POST tests fail safely; private reports/evidence protected.
- [ ] Reporter submits with or without image/PDF; invalid file rejected.
- [ ] Search, filters, pagination and named URL navigation work.
- [ ] Same person cannot inflate affected-user count; own issue counted once.
- [ ] Duplicate suggestion is optional; different asset/location is reportable.
- [ ] Manual routing works without classifier.
- [ ] Real classifier or explicitly labeled mock tested against clear/ambiguous cases; failure leaves pending review.
- [ ] Manager acknowledges and assigns eligible department worker manually; other workers cannot mutate.
- [ ] Worker starts, completes and supplies remarks; no invalid transitions or duplicate completion events.
- [ ] Single work order completion requires reporter verification before closure.
- [ ] Two work orders under same parent; partial completion does not close it.
- [ ] Transfer cancels/replaces order with history; collaboration adds order; pending requests block verification.
- [ ] Reporter rejection reopens parent; selected work orders are reworked; completed unaffected orders preserved.
- [ ] Critical override sorts before ordinary score; score caps and vote rules hold.
- [ ] Overdue, unacknowledged, delayed assignment/start, pending requests appear in correct dashboard scope.
- [ ] Stats count distinct parent issues, handle zero records and missing timestamps.
- [ ] Optional evidence shown safely; audit history records all relevant mutations.
- [ ] Tests and README run instructions verified; limitations documented.

## 10. Course coverage and viva mapping

The seven supplied Markdown files are the source for the Django foundation. The project workflow and algorithms are our design extensions, not claims about the contents of the lectures.

| Course source | Application / concepts to demonstrate |
|---|---|
| `django-lab01.md` | venv, project/apps, MVT, request/response, URL routing, path converters, include, HttpResponse example |
| `lecture02_django_templates.md` | render/context, DTL variables/filters/if/for/empty, base extends/block, include, named URLs, static CSS, 404 |
| `lecture03_django_models.md` | fields/options, `__str__`, Meta ordering, migrations, shell CRUD, filter/exclude/order_by/count/exists, ForeignKey/related_name, on_delete, custom admin |
| `lecture04_django_forms.md` | GET/POST, manual POST action, CSRF, PRG, ModelForm Meta/labels/help_texts/widgets, is_valid/cleaned_data/custom clean, forms.Form, instance/update, confirmed delete, messages |
| `lecture05_django_authentication.md` | User, password hashing, sessions, built-in auth URLs, signup, POST logout, login_required, groups, permissions, ownership and commit=False/form.instance |
| `lecture06_django_cbv_pagination.md` | View dispatch/as_view, TemplateView/ListView/DetailView/CreateView/UpdateView/DeleteView, get_queryset/get_context_data/form_valid, reverse_lazy/get_absolute_url, mixins, paginate_by/page_obj and preserving filters |
| `lecture07_django_file_uploads.md` | static vs media, ImageField/FileField, upload_to, multipart/request.FILES, validation, optional display, downloads, supported cleanup; dev media visibility warning |

For viva: trace a report from URL to view to form to model and template, then trace a manager assignment and worker completion. Explain why WorkOrder is a ForeignKey child, why voting is ManyToMany, why a reporter is not a separate model, why role checks must happen in backend, why critical overrides ranking and why AI cannot directly assign a worker. Explain that classifier output is advisory, analytics are rule-based and deadline monitoring only runs on dashboard load. The detailed OneToOne/M2M usage, transaction.atomic, protected media response, difflib, timestamps and AI adapter are extensions. Do not claim every optional lecture example is implemented unless demonstrated.

## 11. Demo sequence

1. Reporter A submits “Computer 12 cannot boot in Lab 3.” No photo is needed. Show clear AI classification or manual fallback and IT inbox.
2. Reporter B sees same active issue and clicks “I'm affected too”; count and priority increase. A different computer remains reportable.
3. IT manager acknowledges, assigns worker manually and sets deadline. Worker starts/completes with remarks and optional photo. Reporter accepts and parent closes.
4. Report AC malfunction; admin receives uncertain/multi-department case, confirms Electrical + Mechanical, writes work order descriptions. Each manager assigns a worker. Complete only one order; parent unresolved. Finish both; reporter can verify.
5. Reporter rejects a separate resolution with reason; admin or manager reworks selected order. Show history and final acceptance.
6. Show an overdue/unassigned work order and pending collaboration in admin Exception Center; manager sees department scope only. Demonstrate priority board and distinct counts.

## 12. Locked decisions and operating limits (v3.1)

This section is authoritative for the MVP; it resolves the open decisions from v3.0. Decisions are implementation requirements, not claims that implementation or AI tests have already passed.

| Decision | Locked MVP rule |
|---|---|
| Deployment | One configurable organization, local demonstration, Django 5.2 LTS, SQLite, server-rendered templates. No tenancy or production-readiness claim. |
| AI model | Cloudflare Workers AI `@cf/cloudflare/clef-flash`, independent `noul` questions, deterministic policy. No second model or training. Hosted inference only for organization-visible, noncritical reports. |
| AI failure | Save report first, leave pending review if model fails/disabled/uncertain. No worker assignment by AI. |
| Routing | Top >= 0.85, margin >= 0.20, runner-up < 0.65 (including none/unclear), operational department, noncritical report and enabled policy. All other cases manual. |
| Organization | Four roles, one role per account; one department per manager/worker. Public registration is demo-only Reporter signup; privileged roles assigned by admin. |
| Responsibility | One parent issue, one or more work orders; one worker per work order. Admin decides multi-department responsibilities; department managers manually assign and reassign. |
| Visibility | Members see non-sensitive organization-visible issues and their own private issues; operational staff see only necessary department/assigned records, admin sees all. Private evidence uses checked file response, never raw media links. |
| Community impact | One vote per authenticated non-owner on active visible issues; owner counts once; join/unjoin explicit POST, no votes while awaiting verification or closed. No automatic report merge. |
| Priority | Severity 10/25/40/50 + min(1 + unique voters,30) + min(4 * whole days since creation,20); score bands 0–34/35–59/60–79/80–100. Critical override first; score descending, oldest first, stable ID. Recalculate on page load. |
| Verification | Worker completes own order with remarks, optional photo. All required noncancelled orders complete, at least one exists, no pending requests before reporter verifies. Only original reporter closes; rejection requires reason and explicit rework decision. No automatic closure. |
| Escalation | Admin pending review 2h; manager acknowledgement 2h; assignment 4h from acknowledgement; start 4h from assignment; overdue deadline; pending transfer/collaboration/capacity; reopened; verification wait 48h. Dashboard flags only. |
| Analytics | Basic scoped counts, closure rate, mean latest-attempt work duration and overall closed issue elapsed time. Missing timestamps excluded; no predictive analytics or worker productivity ratings. |

### Additional guardrails

- Department managers can acknowledge and assign only their own department's orders. Worker selection is manual from active, available workers of the same department excluding the reporter. Show active task counts; no ranking or skills engine. If no eligible worker, retain departmental ownership and raise capacity request; do not transfer to an unrelated department. Reassignment after start resets the current attempt timestamps and preserves history; completed orders may be reset only via explicit rework. Admin may coordinate reassignment but not perform worker completion.
- Category is optional on submission, and is a descriptive tag, not the source of routing authority. Do not treat an inconsistent category as a second department assignment. Admin or responsible manager can correct category with audit reason; department decisions always live on WorkOrder.
- Critical reports have a separate urgent flag through their reported/confirmed severity and immediate manual review. Do not rely on the dashboard as an emergency service; present a reminder to follow the organization's emergency procedure. A 2-hour monitoring threshold is not a safety response time.
- All state changes use POST/CSRF, scoped objects, explicit checks, transactions for multi-record writes, and an activity record. Duplicate POSTs do not create duplicate orders or events. No unrestricted editing of state fields through the admin UI; workflow transitions go through workflow functions. Use Django admin for configuration and safe inspection.
- On verification rejection, simple issue returns to its manager; complex issue to admin. Rework selected orders only, preserve completed unaffected orders, reset current attempt timestamps and keep historical evidence/remarks in activity history or safe retained references. Never auto-reopen previously closed issues for recurrence; create a new report.
- All evidence optional, completion and rejection remarks mandatory. Limit each file to 5 MiB; accept valid JPG/JPEG/PNG photos and PDF documents; validate actual image via Pillow and PDF type/signature, serve PDF as attachment. Do not claim malware scanning or production file security. No sensitive demo data.
- Status synchronization is explicit after each relevant mutation; never mutate on dashboard GET. Pending requests block verification, and all-cancelled/zero-order issue goes to admin review. No task dependency engine; humans coordinate any required execution order.
- Scoring counts self-reported impact, not objectively verified severity or affected population. Thresholds are configurable prototype policy. The classifier's scores are not guarantees of correctness. Automatic routing remains disabled until evaluation passes; if real inference unavailable, document that feature as incomplete and use manual routing. Mock results are tests only, clearly labeled if shown in demo.
- Phase 1 may begin immediately; perform classifier smoke test early in parallel with foundation, not as a dependency of core development. The full classifier evaluation is Phase 7. Keep the original ten-phase sequence. No new features until acceptance tests pass. If time is short, cut charts, image resizing and detailed timing analytics first, never permission checks or closure rules.

### Remaining empirical checks (not design decisions)

Actual Cloudflare integrated classification results, API access, integration tests, protected media tests, and development effort require recorded execution evidence. The scope is a semester MVP, not a production system. See the current Phase 07 evaluation report and implementation log for provider verification status; historic BART feasibility findings are superseded for runtime selection.
