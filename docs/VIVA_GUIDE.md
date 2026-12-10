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
