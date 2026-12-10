# ResolveLoop

**Issues In. Solutions Out.** ResolveLoop is a Django semester MVP for organizational issue reporting and resolution. Current implementation includes authenticated issue submission and tracking, visibility-aware browsing, search, community impact votes, protected evidence, bounded multi-department manual routing, independent work-order progress, manager transfer/collaboration/capacity requests, admin review, worker completion, reporter verification, and explicit rework. AI routing remains a later phase.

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
