# ResolveLoop

**Issues In. Solutions Out.** ResolveLoop is a Django semester MVP for organizational issue reporting and resolution. Current implementation includes authenticated issue submission and tracking, visibility-aware browsing, search, community impact votes, protected evidence, manual department routing, manager assignment, worker completion, and reporter verification. Cross-department collaboration and AI routing are later phases.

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

Visit `/`, `/about/`, and `/static/css/style.css`. Create a Reporter account at `/accounts/signup/`, then submit and browse reports at `/issues/`. Operational demo accounts are configured by a Super Admin through Django admin with a role group and active department. Staff use the dashboard to route, acknowledge, assign, start and complete work; only the original reporter can verify it. Optional environment variables are listed in `.env.example`; Django does not load `.env` automatically. Export variables in your shell explicitly. SQLite, `Asia/Karachi`, project templates/static and private media storage are configured. Uploaded evidence is served through an authenticated object-scoped view; there is no raw media URL route.
