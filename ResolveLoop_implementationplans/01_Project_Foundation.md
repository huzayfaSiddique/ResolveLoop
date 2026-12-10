# ResolveLoop — Phase 01 — Project foundation

**Product:** ResolveLoop | **Tagline:** Issues In. Solutions Out. | **Repository / project root:** `resolveloop` | **Issue references:** `RL-0001` (primary-key based).

**Dependency:** none. **Owner:** foundation/integration developer. **Goal:** a running Django 5.2 project with two apps, reusable server-rendered layout and reliable local setup. No database domain models or operational logic yet.

Read `00_Shared_Implementation_Contract.md` and V3.1 first. Course basis: `django-lab01.md` sections 01–08 and URL routing; `lecture02_django_templates.md` sections 02–10. TemplateView comes from Lecture 06. Environment secrets and classifier feasibility testing are project extensions.

## Files and deliverables

| Path | Responsibility |
|---|---|
| `manage.py`, `config/{settings,urls,asgi,wsgi}.py` | Django project |
| `accounts/`, `issues/` | Standard app scaffolds with migrations packages |
| `issues/urls.py`, `issues/views.py` | Home/about routes and introductory request/response example |
| `templates/base.html`, `templates/partials/` | Shared title/content blocks, nav, sidebar, messages, pagination |
| `issues/templates/issues/{home,about}.html` | Public pages |
| `static/css/style.css`, `static/images/` | Local styling/assets |
| `requirements.txt`, `.gitignore`, `.env.example`, `README.md` | Reproducible setup |

## Implementation sequence

### 1. Inspect environment and initialize

On Ubuntu/Linux, check Python and pip. Use Python compatible with Django 5.2 (3.10 or newer; select an installed supported version). If project exists, inspect first and skip already completed commands. Use `resolveloop/` as the repository and project root. From that root:

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install 'Django>=5.2,<5.3' Pillow
django-admin startproject config .
python manage.py startapp accounts
python manage.py startapp issues
python -m django --version
```

If venv is missing, install the OS package with user's authorization. Do not install huge AI dependencies into the core environment at this stage. Freeze working core dependencies in requirements.txt after installation. Keep AI dependencies separately in Phase 07.

### 2. Configure project

- Add both app configs to INSTALLED_APPS; retain built-in auth, sessions, messages, admin and staticfiles.
- Keep SQLite at BASE_DIR / `db.sqlite3`; use USE_TZ=True and Asia/Karachi for local display. Read a development secret from environment; document local setup, do not publish real keys. DEBUG only for local demonstration. Local allowed hosts only.
- Set TEMPLATES DIRS to BASE_DIR / `templates`; APP_DIRS=True. Keep standard middleware and context processors.
- STATIC_URL and STATICFILES_DIRS for project static assets. Set MEDIA_ROOT and MEDIA_URL in settings for later fields; never append unrestricted media-serving routes. Private serving is implemented Phase 04.
- Ignore `.venv/`, `.env`, `db.sqlite3`, `media/`, caches and classifier downloads. `.env.example` documents environment variables (no values that are real keys). Explain explicitly that a shell must source variables or application must load them; do not assume .env loads itself.

### 3. URLs and views

Root config includes `issues.urls` at root and `admin/`. Add `accounts.urls` now as empty scaffold or in Phase 03. Use `app_name = 'issues'`. Create home at `/`, about at `/about/`, and an optional simple `/health/` FBV returning HttpResponse("OK") with no private information. Home may be FBV `render` initially then TemplateView; use one of each to demonstrate both patterns. Do not link to routes that do not exist yet.

### 4. Templates and visual foundation

Design a clean light UI: neutral background, dark navy text, indigo primary, consistent status colors. Create a mobile-friendly content container, responsive nav, card/table/form classes and accessible button/focus states. Base uses `{% load static %}`, named URL links and `{% block title %}`, `{% block content %}`. Include navbar/messages/sidebar only where available. Use ResolveLoop as the visible product name and “Issues In. Solutions Out.” as the tagline in the shared layout and landing page. Home describes four differentiators without suggesting they already operate. About describes semester MVP. DTL demonstrations include variables, if, for/empty and filters. Avoid CDN dependencies and JavaScript frameworks.

### 5. Migrate and smoke test

```bash
python manage.py migrate
python manage.py check
python manage.py showmigrations
python manage.py runserver 127.0.0.1:8000
```

Visit `/`, `/about/`, and static CSS URL. Verify named URL reverse and unknown path gives 404. Add minimal Django TestCase for home/about HTTP 200, expected templates and unknown URL. Run tests. Document startup instructions and use Git if already initialized/authorized.

## Independent early AI feasibility spike (not a foundation dependency)

Historical note: the original foundation plan proposed a local BART feasibility spike. That provider is superseded by the approved Phase 07 Cloudflare Workers AI Clef-flash decision; do not install or load BART dependencies. Current provider setup and evaluation requirements are defined in `07_AI_Hybrid_Routing.md`.

## Acceptance tests

| Test | Expected |
|---|---|
| Fresh setup from README | Django installs and starts |
| `manage.py check` | No system check errors |
| Home and about | Render shared layout and CSS |
| Reverse named URLs | Correct paths without hardcoded links |
| Unknown route | 404 |
| Git review | No keys, database, media or venv committed |
| Phase isolation | No unsupported AI or operational claims |

## Gate and handoff

Deliver repository scaffold, working requirements, screenshots optional, test results, README and phase log. Commit suggestion `phase-01-foundation`. Stop if setup or template tests fail. Phase 02 owns all six domain models. Viva: explain MVT, project vs app, virtualenv, URL routing, render/context, extends/include, static vs media.
