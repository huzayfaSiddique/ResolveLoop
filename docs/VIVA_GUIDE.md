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
