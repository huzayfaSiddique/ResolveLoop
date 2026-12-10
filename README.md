# ResolveLoop

**Issues In. Solutions Out.** ResolveLoop is a Django semester MVP for organizational issue reporting and resolution. Current implementation includes authenticated issue submission and tracking, visibility-aware browsing, search, community impact votes, protected evidence, bounded multi-department manual routing, independent work-order progress, manager transfer/collaboration/capacity requests, admin review, worker completion, reporter verification, and explicit rework. Phase 07 adds an optional local BART classifier; real model evaluation is pending, and automatic routing remains disabled.

## Setup

Requires Python 3.10+. From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py test
python manage.py runserver 127.0.0.1:8000
```

Visit `/`, `/about/`, and `/static/css/style.css`. Create a Reporter account at `/accounts/signup/`, then submit and browse reports at `/issues/`. Operational demo accounts are configured by a Super Admin through Django admin with a role group and active department. Admins can route a report into one to ten required tasks; managers request transfers, collaboration or capacity review from their own orders. Each order progresses independently, and only the original reporter can verify the parent issue after all required work is complete. Optional environment variables are listed in `.env.example`; Django does not load `.env` automatically. Export variables in your shell explicitly. SQLite, `Asia/Karachi`, project templates/static and private media storage are configured. Uploaded evidence is served through an authenticated object-scoped view; there is no raw media URL route.

Phase 07's local classifier uses the approved `facebook/bart-large-mnli` model through a lazy adapter. `RESOLVELOOP_AI_ENABLED` and `RESOLVELOOP_AUTO_ROUTE_ENABLED` both default to `False`. Optional AI dependencies are kept separate in `requirements-ai.txt`; no versions are pinned there until a supported environment successfully loads and evaluates the model. Keep automatic routing off until the real 20-case evaluation gate in `docs/phase07_ai_evaluation.md` passes. Mocked tests do not establish model accuracy.
