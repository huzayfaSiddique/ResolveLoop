# Viva guide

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
