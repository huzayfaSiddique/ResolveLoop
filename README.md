# ResolveLoop

**Issues In. Solutions Out.** ResolveLoop is a Django semester MVP for organizational issue reporting and resolution. Current implementation: Phase 01 foundation; operational workflows are not implemented.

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

Visit `/`, `/about/`, and `/static/css/style.css`. Optional environment variables are listed in `.env.example`; Django does not load `.env` automatically. Export variables in your shell explicitly. SQLite, `Asia/Karachi`, project templates/static and future media paths are configured. No public media route is configured.
