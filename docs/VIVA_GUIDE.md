# Viva guide

## Phase 11 — Frontend V2

- **Design decision:** V1 was rejected. V2 explored three independently rendered concepts, compared them against a weighted review rubric and chose the resolution atlas. The final design uses the handoff path itself as the main visual, warm paper surfaces, graphite, signal orange and lime markers. It avoids the former orbit motif and adds no remote fonts, framework or runtime dependency. See `docs/frontend/design-notes.md` and the screenshots in `docs/frontend/evidence/`.
- **Shared shell:** `templates/base.html` supplies the skip link, role-aware convenience navigation, main landmark, Django messages, favicon and footer. `static/css/style.css` owns design tokens, page composition, breakpoints, visible focus, status treatments and reduced motion.
- **Native interaction:** `static/js/app.js` collapses mobile navigation, closes it with Escape and restores focus. It announces selected file names with safe `textContent`. On manual routing it reveals the existing pre-rendered formset rows on demand; all ten fields remain present without JavaScript, and Django still owns validation and POST/CSRF handling.
- **Page intent:** Public pages tell the real report → coordinate → verify story. Signup is explicitly Reporter-only. Reporter/community pages foreground visibility, follow-through and the reporter’s decision. Super Admin, Manager and Worker screens focus on their existing queues, scoped tasks and human actions. Analytics are actual database counts and timestamp averages, with method notes rather than invented charts.
- **Workflow and security:** Form markup preserves Django fields, names, CSRF tokens and actions. The user interface never changes authorization. Private/visible-report language reflects the Cloudflare boundary; AI scores are called independent suggestions, not certainty. Evidence links remain on the protected view. A 403 screen explains the restriction and offers authorized navigation.
- **Actual browser evidence:** Playwright screenshots were rendered from the live Django server against an isolated, synthetic SQLite review database at desktop, tablet, phone and 320px widths. A screenshot review found and corrected the tablet hero collision, mobile journey-label collision, rejected V1-like ring backdrop, routing formset overload and separated verification radio controls. The mobile menu was keyboard tested. A complete synthetic report lifecycle was exercised: Super Admin route, Manager acknowledge/assign, Worker start/complete, Reporter verify. The resulting closed issue exists only in `/tmp/resolveloop-frontend-review.sqlite3`; the project database was not used.
- **Automated evidence:** Current V2 focused and full-suite results are recorded in the Phase 11 V2 implementation-log section. Automated tests do not constitute a formal WCAG audit. Historical Phase 11 V1 checks remain under their original log entry, marked superseded.

### Demo and likely questions

1. Open `/` at desktop and phone sizes. Point to the report, coordination and reporter-check stages; explain that the SVG is a visual map of existing workflow states, not a live metric.
2. Open signup and login. Explain Reporter-only public registration and why role assignment remains administrative.
3. As Super Admin, open operations and route a report. Add a second form row and explain progressive enhancement over the unchanged Django formset.
4. As Manager and Worker, acknowledge, assign, start and complete the task. As the original Reporter, read the resolution remarks and accept or request rework.
5. Open Analytics and explain count definitions, timestamp sampling and why there are no invented rates or forecast graphics.
6. **Why Django templates and native JavaScript?** They retain the current server-rendered application architecture and enhance existing forms/routes without a separate framework runtime or build pipeline.
7. **Does role-aware navigation secure a page?** No. It helps a user find authorized destinations; backend view and object checks remain the security boundary.
8. **Why does the routing page start with one department task?** The formset remains the same ten-row Django formset. JavaScript only hides blank rows and reveals existing rows when requested; the no-JS server form still renders all rows.
9. **How was the entire lifecycle verified without touching local data?** A separate temporary settings module pointed the live review server at a disposable synthetic SQLite database and temporary media directory.
10. **What accessibility evidence exists?** Semantic landmarks/headings, skip link, visible keyboard focus, labeled controls, status text as well as color, Escape-to-close navigation, reduced-motion handling and 320px reflow screenshots. This is evidence, not a WCAG conformance certification.

## Phase 01 — Foundation

- **MVT:** URL configuration selects a view; views handle requests and render templates. This phase has no domain models.
- **Project and apps:** `config` holds site-wide configuration; `accounts` and `issues` separate feature areas.
- **Request flow:** `config/urls.py` includes `issues.urls`; `issues:home` maps to an FBV and `issues:about` to `AboutView`. The templates extend `base.html` and include reusable layout parts.
- **DTL:** Home receives a highlights list from the view and uses `for`/`empty`; shared templates use named URL tags and message condition/loop tags.
- **Static and media:** CSS is a public static asset. Media paths are configured for later phases, but there is no raw media route.
- **Environment:** `.venv` isolates Django and Pillow. `requirements.txt` records verified versions. `.env` is not automatically loaded; shell variables must be exported explicitly.

## Demo

Run `python manage.py runserver 127.0.0.1:8000`; show `/`, `/about/`, and `/static/css/style.css`. Explain that operational workflows remain unimplemented.

## Phase 02 — Models and relationships

- The app-owned models map to Django tables; migrations record schema changes and are applied with `migrate`.
- `Issue` has multiple `WorkOrder` rows through a ForeignKey, while affected users use ManyToMany. `UserProfile` is OneToOne with the built-in account.
- Department deletion is protected when referenced. Optional file fields can remain empty; generated stored filenames are opaque UUIDs.
- Admin supports configuration and read-only workflow inspection; workflow state changes belong in explicit functions in later phases.

## Phase 03 — Authentication and access

- Signup uses `UserCreationForm`; the server assigns only the Reporter group and creates an empty-department profile atomically. Password hashing is handled by Django.
- `role_of` accepts exactly one operational group and requires active department membership for managers/workers. Super Admin is determined only by active superuser status.
- `visible_issues`, `accessible_issues` and `accessible_orders` build separate ORM querysets. Scope is applied before detail pages are added in later phases.
- Logout uses Django's built-in `LogoutView` and POST form with CSRF. A middleware guard restricts Django admin to active superusers.

## Phase 04 — Reporter portal

- **Create flow:** `IssueCreateView` binds `IssueForm` to POST data and `request.FILES`. The explicit ModelForm field list is the input allowlist. Form cleaning trims required text, limits categories to active rows, and checks photo/PDF size and content. `form_valid()` supplies the logged-in reporter and pending-review/manual-review defaults, saves the issue plus audit event in one transaction, then redirects to the named detail URL (POST/Redirect/GET).
- **Browse flow:** `IssueListView`, `MyReportsView` and `AffectedIssuesView` each start from a purpose-specific queryset. `IssueSearchMixin` validates GET filters through `SearchForm`; `ListView` paginates ten records and `QueryDict.urlencode()` preserves filters when moving pages. Community list starts from visible issues only.
- **Detail and permissions:** `IssueDetailView.get_queryset()` uses `accessible_issues()` before resolving the requested object, so inaccessible private IDs return 404. Owners and relevant operational staff get expanded report fields; community members see the visible report and its evidence but not owner-only asset/severity fields.
- **Edit/delete:** only the owner can edit a pending-review report with no work orders or pending requests. The view rechecks these conditions and vote-related visibility changes inside a transaction before saving. Deletion is restricted to a superuser and eligible pending-review records with no operational activity, votes or pending request; GET displays confirmation and POST performs deletion. Media cleanup runs only after the database transaction commits.
- **Voting:** the POST-only vote view rejects private, closed, awaiting-verification and own reports. It rechecks eligibility within a transaction, adds/removes the authenticated member through the ManyToMany relation, and logs only an actual change. This is a self-reported impact count, not a verified headcount.
- **Evidence:** templates link to `issues:evidence`, never `FieldFile.url`. The evidence view allowlists kinds, scopes the issue, opens through storage, uses a safe stored basename, serves images inline and PDFs as downloads. This replaces the lecture's DEBUG media URL example to preserve object-level privacy.
- **Course links:** Lecture 04 ModelForms, validation, CSRF, and PRG; Lecture 05 auth/ownership; Lecture 06 `ListView`, `DetailView`, form CBVs, `get_queryset()` and pagination; Lecture 07 upload fields, size/type validation and file cleanup. Protected object-scoped delivery is an intentional security extension.

### Demo and likely questions

1. Sign in as Reporter, create a visible report with no files, then create one with a valid photo/PDF. Show that submitted owner/status/routing values cannot override server defaults.
2. Sign in as a second Reporter. Search/page through visible reports, join and unjoin one, and open its evidence. Try a private report URL and confirm it is not found; test the owner's vote and a closed report vote.
3. Return as the owner and edit while pending review. Explain why edits stop once routing/work orders or a pending request exist. Show that the superuser's GET confirmation does not delete; POST is required.
4. **Why ModelForm?** It maps model validation to inputs while the explicit field list prevents users from setting workflow ownership/state.
5. **Why separate querysets?** Public visibility, ownership and operational role access differ; scoping before object lookup avoids leaking private records.
6. **Why no `.url` in templates?** A media URL would bypass object authorization. The checked evidence view applies the access queryset before opening storage.
7. **Why POST/CSRF and redirect?** Votes and CRUD change data; POST plus CSRF prevents forged mutations, and redirect prevents resubmission on refresh.

- **Observed automated evidence:** `manage.py test issues.tests.ReporterPortalTests` passed 16 tests; full `manage.py test` passed 38 tests. `manage.py check`, migration drift check and `git diff --check` passed; `showmigrations` showed every listed migration applied. Live-browser visual behavior remains pending because loopback binding previously failed with `[Errno 1] Operation not permitted`.

## Phase 05 — Manual resolution lifecycle

- **Admin route:** `/management/` uses the Super Admin role check and shows pending reports oldest first. `RoutingForm` offers active departments only and verifies an active Department Manager exists. The admin reviews the report and confirms its provisional severity, supplies a task description, and POSTs to `issue_route`. `create_work_orders()` rechecks role, issue state, department and manager, creates exactly one manual WorkOrder, changes the parent to `open`, and records the old/new status.
- **Manager acknowledgement and severity:** `/department/` is scoped with `accessible_orders()`. The manager opens an order in their department and POSTs a severity review/acknowledgement. Changing severity requires a reason; a critical report cannot be downgraded until the admin has confirmed its severity. The workflow helper rechecks the manager’s role, department, order state and parent state.
- **Assignment:** the manager assigns a future timezone-aware deadline and chooses an active, available Worker in that same department, excluding the reporter. The form displays each eligible worker’s assigned and in-progress task count without ranking them. The helper repeats the role, department, availability, reporter and deadline checks. Reassignment/deadline changes require a reason; a worker change after work started resets the current attempt while retaining its history. A deadline-only change preserves the active attempt.
- **Worker execution:** `/worker/` lists only work assigned to the signed-in Worker. The worker POSTs start, then submits required completion remarks and an optional validated image. The workflow rejects completion before start, repeat actions, stale states, work on closed/reopened/awaiting issues, and self-work on the reporter’s own issue. Completion records an IssueUpdate with actor and evidence; synchronizing the parent moves it to `awaiting_verification` only when every required non-cancelled order is complete and no request is pending.
- **Reporter decision:** only the original reporter gets the verification form. The form accepts or rejects; rejection requires a reason. `verify_issue()` rechecks all orders, pending requests, owner identity, active role and self-verification history. Acceptance sets `closed_at`; rejection sets `reopened` and requires an explicit manager/admin rework plan.
- **Rework:** the manager’s department scope limits selectable completed orders. The manager explains the rework and selects only the completed order(s) that need another attempt. The workflow retains remarks/evidence in IssueUpdate history, resets only selected attempts, and explicitly synchronizes the parent back to `open`; it never reopens a closed report.
- **Evidence:** issue photos/PDFs, resolution photos and history evidence all use the checked evidence view. Reporters see their own resolution progress and evidence but not internal task instructions; managers see only their department orders; workers see only their assignments. No template uses a raw media URL.
- **Course links:** Lecture 03 ORM and ForeignKey queries; Lecture 04 server-side forms, input cleaning, CSRF and PRG; Lecture 05 Groups and backend authorization; Lecture 06 view/queryset customization and URL request flow; Lecture 07 multipart uploads and file validation. Transactions, status synchronization, audit invariants and object-scoped evidence are deliberate course extensions.

### Demo and likely questions

1. Sign in as Super Admin, open the review queue, inspect the report, confirm its severity and route it to an active department with a manager.
2. Sign in as that Department Manager, acknowledge the order, review severity, and assign an available same-department Worker with a future deadline.
3. Sign in as the assigned Worker, start the order, submit completion remarks and a photo. Show the parent becomes “Awaiting verification,” not closed.
4. Sign in as the reporter, review remarks/photo and accept to close; repeat with a rejected resolution and show the manager’s explicit rework selection and retained history.
5. **Why workflow helpers?** They centralize role, object, status and transaction checks so every endpoint follows the same rules.
6. **Why is completion different from closure?** Workers report completed work; only the original reporter verifies the result.
7. **Why do dashboards use scoped querysets?** Hiding buttons is not authorization; a guessed work-order ID must still return 404 outside the user’s department/assignment.
8. **Why keep prior completion evidence?** Rework resets the current attempt but the audit history must still explain what was tried and what the reporter rejected.

- **Observed automated evidence:** final full `manage.py test` passed 62 tests, including 20 workflow tests and 4 manual-workflow request tests; `manage.py check` and migration drift check passed; all migrations were applied. Live-browser demonstration remains pending because loopback binding previously failed with `[Errno 1] Operation not permitted`.

## Phase 06 — Cross-department work orders and collaboration

- **Initial routing:** the Super Admin route page combines `RoutingForm` severity confirmation with a standard `DepartmentTaskFormSet`. The formset accepts one to ten nonblank department/task rows, checks active managers, and rejects exact duplicate pairs. `issue_route()` validates both form layers before calling the transactional `create_work_orders()` helper, which repeats each check, creates all required orders and audit events, and opens the parent once. A failed row creates no partial orders.
- **Parent progress:** the parent Issue remains the single reporter-facing record. Required counts exclude cancelled orders; completed counts include only completed required orders. Admins can inspect all children, including cancelled history. Managers see their department's child records and safe aggregate counts; workers see assigned orders and safe counts. Reporters see parent-level counts and safe progress/evidence while task instructions and request reasons remain internal.
- **Requests:** a manager can submit transfer, collaboration or capacity requests from an order in their department. `request_department_change()` locks and rechecks the parent/order, role, target department and pending duplicate before appending an `IssueUpdate` with action `department_request`; it does not change ownership. `sync_issue_status()` prevents verification while any request is pending. Manager dashboards show only requests attached to their own noncancelled department orders.
- **Admin decisions:** the request queue and review endpoint are Super Admin only. `RequestDecisionForm` requires approve/reject and a reason, and asks for a distinct task description for collaboration. `review_department_request()` locks the original audit event and source order, requires the event to remain pending, checks the active target manager, then atomically updates request state, records a separate decision event and applies effects. Transfer cancels the old order and adds a replacement; collaboration adds an order and keeps the source; capacity adds no order. Rejection keeps the current order. A repeated review cannot apply effects twice.
- **Rework and configuration safety:** after reporter rejection, managers can plan rework only when the parent has one required order; a Super Admin coordinates multi-order rework. Only selected completed orders reset; other completed work remains intact. Prior completion evidence and attempt timestamps are recorded in history. Admin forms prevent deactivating a department with active assignments, a Worker with assigned active work, or the sole active Manager for a department with active work.
- **Access checks:** order details and request POSTs start from `accessible_orders()`, so transfer cancellation removes the former department's operational access. A public report can remain visible to members, but its child task descriptions and request reasons are not shown to unrelated users. Evidence continues through the existing authorized evidence view.
- **Course links:** Lecture 03 ForeignKey/reverse QuerySets and aggregate queries; Lecture 04 Django Form/FormSet validation, POST and PRG; Lecture 05 role and object authorization. Transactional multi-record workflow, audit request state and cross-department coordination are product-specific extensions; no model, app, dependency or migration was added.

### Demo and likely questions

1. As Super Admin, route one report to two departments (or two distinct responsibilities in one department). Show one Issue with two pending WorkOrders, then submit a duplicate pair and show no partial save.
2. Complete one department's task while the other remains pending; show the parent stays unresolved and the reporter cannot verify. Complete all required orders and show parent verification becomes available only when no request is pending.
3. As a Department Manager, request a transfer and inspect the pending request in the manager queue. As Super Admin, approve it and show the source cancelled, replacement created, and old department access removed. Repeat with collaboration/capacity or rejection to explain their distinct effects.
4. Reject a multi-order resolution and show that a manager is denied multi-order rework while the Super Admin can select only the completed task needing another attempt.
5. **Why keep one parent Issue?** It is the reporter's single record; each department owns only its independent WorkOrder, while the parent derives aggregate progress.
6. **Why store requests in IssueUpdate?** Requests and decisions are audit events tied to an issue/order, so they fit the existing history contract without adding another model.
7. **Why cancel instead of delete during transfer?** The old assignment and its audit trail remain visible to the administrator while active department scopes exclude the cancelled order.
8. **Why use transactions and locks?** All route rows and all decision side effects must succeed together, while locking and a pending-state check prevents duplicate concurrent approvals.

- **Observed automated evidence:** `.venv/bin/python manage.py check` passed; `makemigrations --check --dry-run` reported no changes; `showmigrations` showed all listed migrations applied; full `.venv/bin/python manage.py test` passed 81 tests. Live-browser smoke is not repeated because a prior bind attempt was denied with `[Errno 1] Operation not permitted`; test-client behavior is the substitute and does not establish visual/network behavior.

## Phase 07 — AI classification and hybrid routing

- **Creation flow:** `IssueCreateView.form_valid()` saves the report and creation audit event in a transaction first. When AI is enabled, reporter-marked critical and private reports are recorded for Super Admin review without calling the provider. Only organization-visible, noncritical reports send title and description; location, identity, asset identifier, photos and attachments are excluded.
- **Adapter:** `classify_departments()` rebuilds independent `noul` questions from current active Department rows on every request. Stable `department_<id>` keys, `none_unclear`, and `critical_safety` are sent to Cloudflare Workers AI `@cf/cloudflare/clef-flash`. The adapter uses stdlib `urllib`, Bearer auth and a 10-second timeout. It validates exact answer keys, types and finite 0–1 values. Expected provider errors become sanitized failure codes and manual review.
- **Policy:** `decide_routing()` owns thresholds: department >=0.85, margin >=0.20, strong second >=0.65, safety >=0.50. `none_unclear` at least as high as the best department is manual review. With one department the missing runner-up is zero. Critical severity, safety, ambiguous scores, unavailable departments/managers, private reports and failures stay in Super Admin review.
- **Workflow:** `apply_ai_routing()` rechecks the pending issue and manager eligibility after inference. It creates exactly one unassigned work order only for an eligible clear route. It cannot assign workers, split tasks, close issues or bypass reporter verification. Database writes remain atomic; the external request occurs after the issue-save transaction.
- **Privacy limitation:** Private and critical reports never leave the application. Visible free text may still contain sensitive details, so demonstrations must use synthetic non-sensitive reports. The model is hosted externally and requires account credentials/network access.
- **Evaluation:** `evaluate_clef.py` and `clef_evaluation_results.json` preserve the original standalone evidence (20/20 calls, 19/20 routing agreement, 9/10 clear direct routes, zero incorrect direct routes). The integrated run uses the production adapter and policy; its separate report is `docs/evaluations/clef_integrated_20261210_151149.json` (20/20 calls and decisions, 10/10 clear direct routes, zero incorrect direct routes, 4/4 multi-department detections, 2/2 unrelated manual decisions, safety case passed; mean 0.470s, 15,949 input tokens). The gate passed, but application auto-routing remains off by default and was not enabled.
- **Course links:** Lecture 04 form validation and POST/Redirect/GET; Lecture 05 authentication and authorization. The hosted classifier, HTTP adapter, independent-score policy and transactional workflow are Phase 07 extensions.

### Demo and likely questions

1. Show `.env.example`: both AI flags default false and Cloudflare credential placeholders are empty. Submit a report and show that manual operation works without configured inference.
2. Explain the test-only mocked clear result and uncertain result. Clearly label these as policy tests, not real predictions. Show the Super Admin suggestion display from the test-covered UI and the unchanged manual routing page.
3. Show the preserved synthetic evaluation and the integrated report if a real run is available. Keep those evidence sources distinct and keep automatic routing disabled unless the integrated gate passes.
4. **Why Clef-flash?** It answers independent decision questions tied to current department records. Those scores can overlap and are advisory, not calibrated certainty.
5. **Why a `none_unclear` question?** It makes unrelated or insufficiently described reports a manual-review case instead of forcing a department choice.
6. **Why save before inference?** A provider failure must not lose the user's report. The later workflow rechecks current state and eligibility before creating an order.
7. **Why block private and critical reports from the API?** The approved privacy boundary keeps them in human review; even visible reports are demonstrated with synthetic non-sensitive text because free text can contain sensitive details.

- **Observed automated evidence:** `.venv/bin/python manage.py test` passed 98 tests; focused Phase 07 tests passed 17 tests. `check` passed with no issues, migration drift check reported no changes, and all listed migrations were applied. A separate integrated real API evaluation passed as summarized above. No live browser smoke was run in this migration; the test suite exercised the existing request path and mocked external HTTP.

## Phase 08 — Duplicate suggestions and community priority

- **Duplicate policy:** `find_duplicates()` in `issues/intelligence.py` normalizes punctuation, letter case and whitespace, then considers only visible issues in pending-review/open/in-progress/reopened states at the same normalized location. If both asset identifiers are present they must match. `SequenceMatcher` compares the combined title/description at a 0.70 threshold; suggestions are sorted by similarity and primary key and capped at three.
- **Intake request flow:** `IssueCreateView.form_valid()` calls duplicate detection only after form validation and before saving the issue or calling the classifier. The review template offers the existing CSRF-protected `issue_vote` POST for joining, or a second POST to explicitly create a separate report. The second POST revalidates all values. File contents are not stored between requests; reporters must select optional files again.
- **Priority policy:** `calculate_priority()` is a pure helper. It adds severity points (10/25/40/50), capped impact points (1–30), and up to 20 waiting points (4 per elapsed day), then applies the documented bands. Critical severity remains labeled Critical. `has_urgent_safety_flag()` keeps a critical model safety result at the top until a manager confirms the severity.
- **Board processing:** Admins see each unresolved parent once; managers see only noncancelled work orders from their own department; workers see the inherited parent score on assigned work. Scores are computed during GET handling, sorted before pagination and never stored. The priority helper annotates distinct non-owner votes so each parent impact count is calculated consistently.
- **Course links:** Lecture 03 ORM relationships, filters, annotations and ordering; Lecture 04 ModelForm validation, POST and PRG; Lecture 06 list filtering and pagination. `SequenceMatcher` and the score formula are small standard-library/domain-policy extensions. No model, migration or dependency was added.

### Demo and likely questions

1. Submit a synthetic report matching an active public issue at the same location. Join it, then show that only the existing issue's affected-member count changed. Repeat and continue to demonstrate a separate report is saved only after a second validated POST.
2. Show that private, closed, awaiting-verification, wrong-location and conflicting-asset reports are not suggested. Explain that suggestions are approximate and never merge records.
3. Open the Super Admin board, vote for a public issue as another reporter, and reload to show the score updates dynamically without a stored priority field. Open the manager/worker boards to show department scoping and inherited priority.
4. **Why calculate priority on page load?** The inputs are current severity, affected people and elapsed age. A pure calculation keeps the score fresh and avoids stale stored scores or dashboard writes.
5. **Why is a duplicate match only a suggestion?** Similar wording and location are not proof of one incident; the reporter chooses to join or continue.
6. **Why repeat validation after Continue?** Hidden fields are user-controlled input; the second POST must be treated like any other report submission.

- **Observed automated evidence:** `.venv/bin/python manage.py test issues.test_phase08 --verbosity 1` passed 17 tests; full `.venv/bin/python manage.py test --verbosity 1` passed 115 tests. `manage.py check` reported no issues, migration dry-run reported no changes, all listed migrations were applied, and `git diff --check` plus `.venv/bin/python -m compileall -q issues` passed. Live browser behavior remains unverified in this environment.


## Phase 09 — Exception monitoring and analytics

- **Exception policy:** `get_exceptions(user, now)` in `issues/intelligence.py` takes one timezone-aware timestamp and returns keyed, read-only groups. Strict cutoffs are created/routed time older than 2h, acknowledgement/assignment time older than 4h, and verification wait older than 48h; overdue uses `deadline < now`. Pending transfer/collaboration/capacity requests, reopened issues and active critical safety flags appear immediately. Completed/cancelled orders and closed-parent orders do not appear in the active overdue group.
- **Access scope:** Super Admin queries are organization-wide. Manager orders start from `accessible_orders()` and related issue/request queues are derived from the manager's department. The analytics route rejects Reporter and Worker roles. No global issue counts or closure rate are placed in a manager analytics context.
- **Metrics:** `get_dashboard_counts(user, now)` counts parent issues separately from work orders, labels department involvement as distinct per department, computes closure rate safely, and averages only nonnegative timestamp pairs. Work duration is the latest completed attempt fields; resolution time includes reporter verification; assignment elapsed is routed-to-assigned, not manager processing time. Missing/invalid pairs show N/A with a zero sample count.
- **Request flow and course mapping:** `/analytics/` renders DTL summaries from a role-checked FBV. Admin/manager dashboards include exception groups without changing timestamps or workflow status on GET. Lecture 03 QuerySets, `Count(distinct=True)`, filters and timestamps; Lecture 02 view context, template inheritance/includes and named URLs. Time arithmetic and monitoring policy are small domain extensions.

### Demo and likely questions

1. Create synthetic pending-review, unacknowledged, assigned, overdue, reopened and verification-wait examples with explicit timestamps. Compare them to the admin Exception Center; log in as a manager and confirm only that department appears.
2. Open Analytics as Super Admin and compare issue, open-order and department-involvement counts with database records. Show a multi-department parent counted once globally and once in each involved department's count.
3. Open Analytics as a manager and show department work-order counts and worker active workloads. Try the route as a Reporter and Worker to show the server-side 403 response.
4. Repeat dashboard GETs and compare issue/order/request statuses and audit count; GET must only calculate and display.
5. **Why use strict elapsed thresholds?** Exactly at a threshold is not yet delayed; the comparison consistently means older than.
6. **Why separate work duration and issue resolution time?** Work duration measures a current work-order attempt; issue resolution includes coordination and reporter verification.
7. **Why no background task?** The approved MVP needs a current read-only exception view on dashboard load; it does not require a scheduler or automatic action.

- **Observed automated evidence:** `.venv/bin/python manage.py test issues.test_phase09 --verbosity 1` passed 14 tests; `.venv/bin/python manage.py test --verbosity 1` passed all 129 tests. System check, migration drift check, `showmigrations`, compile and diff checks passed. Live browser behavior remains unverified; Django Client exercises role access, route output, scoped action links and non-mutating GET behavior.

## Phase 10 — Integration testing, demo seed and final walkthrough

- **Seed command:** `python manage.py seed_demo` accepts no user-supplied records. It requires `DEBUG=True` and an empty local database; a successful seed creates synthetic departments, categories, role accounts, issues, work orders and audit events inside one transaction. It calls the existing workflow functions for normal state changes. A complete fixture is a no-op on rerun; partial or populated state raises `CommandError` without deletion. Generated passwords are printed to the local operator once and are never committed or documented.
- **Inputs and effects:** No complaint text is sent to Cloudflare. The fixture includes one private report, visible pending review, a two-department issue with one completed order, a rejected resolution, an overdue order, transfer/collaboration/capacity requests, an awaiting-verification issue and a closed example. Historical overdue timestamps are set explicitly as synthetic fixture data after valid assignment.
- **Course concepts:** Lecture 03 ORM creation and relationships; Lecture 04 validation, POST transitions and transaction-safe workflows; Lecture 05 built-in users/groups and role checks; Lecture 06 named URLs and view/client integration; Lecture 07 protected evidence behavior remains covered by existing upload tests. The seed command is a Django management command extension, not a request/view or new architecture layer.
- **Automated evidence:** `docs/test_report.md` traces T01–T30 to existing/new tests. A clean temporary checkout installed pinned dependencies, migrated a new database, ran `seed_demo`, passed system/migration checks and passed the full suite (135 tests). Seed safety/idempotency and full multi-department completion each have explicit tests.
- **Demo flow:** Follow `docs/demo_script.md` for review/routing, manager assignment, worker completion, reporter verification, rework, monitoring, analytics and privacy. Use only synthetic data. Automatic routing remains disabled by default; the cited real Phase 07 evaluation is separate from mocked test output.
- **Likely questions:** Why does seeding refuse a populated DB? It protects existing organizational data and is only for disposable local demos. Why call workflow functions? They enforce the same permission, status, transaction and audit invariants as real requests. Why print random passwords? The synthetic accounts need local access without committing a reusable secret; the operator receives them once. Why is browser rehearsal still pending? This environment previously denied local socket binding and lacks browser automation, so client tests are functional evidence but not a visual check.
- **Limitations:** SQLite tests do not prove production concurrency. The external provider's real 20-case evidence remains the Phase 07 report; Phase 10 did not spend additional inference calls. No production deployment or security certification is claimed.
