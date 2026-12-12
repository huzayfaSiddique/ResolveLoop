# ResolveLoop

**Issues In. Solutions Out.** ResolveLoop is a Django semester MVP for organizational issue reporting and resolution. Current implementation includes authenticated issue submission and tracking, visibility-aware browsing, duplicate suggestions with an explicit join-or-continue choice, community impact votes, explainable dynamic priority boards, read-only exception monitoring and scoped analytics, protected evidence, bounded multi-department manual routing, independent work-order progress, manager transfer/collaboration/capacity requests, admin review, worker completion, reporter verification, and explicit rework. Phase 07 uses Cloudflare Workers AI Clef-flash for optional issue classification; automatic routing remains disabled by default.

The current frontend is the owner-authorized Phase 11 V2 redesign: a purpose-built report-to-verification experience with distinct Reporter, Super Admin, Manager and Worker workspaces. It uses Django templates, responsive CSS and small native JavaScript enhancements without a frontend framework, build pipeline or remote asset dependency. The earlier V1 design is retained as superseded history; the current design record and screenshot evidence are in [`docs/frontend/design-notes.md`](docs/frontend/design-notes.md).

![ResolveLoop V2 landing page](docs/frontend/evidence/ui5-home-desktop.png)

## Setup

Requires Python 3.10+. From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py check
python manage.py test
python manage.py runserver 127.0.0.1:8000
```

`seed_demo` creates synthetic accounts and issues for local presentation and prints generated passwords once to the operator. It runs only with `DEBUG=True` against an empty database; it refuses to add data to an existing organization and never deletes or resets records. Run it before creating any users or departments. The command is idempotent after a successful seed. For an ordinary fresh setup without the demo fixture, omit that command, create a Super Admin with `python manage.py createsuperuser`, and configure roles through Django admin.

Visit `/`, `/about/`, `/dashboard/`, and `/issues/`. Admins can route a report into one to ten required tasks; managers request transfers, collaboration or capacity review from their own orders. Each order progresses independently, and only the original reporter can verify the parent issue after all required work is complete. Optional environment variables are listed in `.env.example`; Django does not load `.env` automatically. To export a local `.env` for the current shell, run `set -a; . ./.env; set +a` from the repository root. Keep `.env` private and never commit it. SQLite, `Asia/Karachi`, project templates/static and private media storage are configured. Uploaded evidence is served through an authenticated object-scoped view; there is no raw media URL route.

New reports may show up to three organization-visible, active reports with similar wording, exact normalized location and compatible asset identifiers. Reporters can join an existing report through the existing vote action or explicitly continue creating a separate report. Suggestions do not merge reports. Administration and department manager boards calculate a priority score from severity, affected-member count and age at page load; workers see the inherited score for assigned tasks. Scores are not stored, and critical reports/unreviewed safety flags sort first.

Admin and manager dashboards also show read-only work exceptions calculated from current timestamps: delayed review/acknowledgement/assignment/start, overdue active orders, pending departmental requests, reopened reports, verification reminders and immediate critical safety flags. The /analytics/ page is available to active Super Admins and Department Managers. Managers see their department's workload metrics only. Threshold defaults (2-hour review/acknowledgement, 4-hour assignment/start, 48-hour verification reminder) are prototype settings in config/settings.py, not service-level guarantees. Dashboard visits do not change workflow state; no background monitor, notifications or automatic closure is used.

Phase 07 uses the Cloudflare Workers AI model `@cf/cloudflare/clef-flash`, through the Python standard-library `urllib` client. Set `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, and optionally `CLOUDFLARE_AI_MODEL` in the shell; the configured model defaults to `@cf/cloudflare/clef-flash`. Both `RESOLVELOOP_AI_ENABLED` and `RESOLVELOOP_AUTO_ROUTE_ENABLED` default to `False`. Only organization-visible, noncritical reports are sent, using title and description; private and reporter-marked critical reports go to Super Admin review without external inference. Use non-sensitive demonstration data. Visible descriptions may still contain sensitive information, and requests depend on an external hosted provider. Keep automatic routing off until the integrated 20-case gate passes; mocked tests do not establish model accuracy. The original standalone evaluation and results are preserved in `evaluate_clef.py` and `clef_evaluation_results.json`; run `python scripts/evaluate_clef_integrated.py` for a separate integrated evaluation report.

For a walkthrough use [`docs/demo_script.md`](docs/demo_script.md). The test matrix and latest observed verification are in [`docs/test_report.md`](docs/test_report.md).
