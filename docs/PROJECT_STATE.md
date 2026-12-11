# ResolveLoop — Project state

**As of:** 2026-12-11

- Product baseline: V3.1. Governance: AGENTS.md v1.2; phase-wise approval and handover rules apply.
- Runtime: Python 3.14.4, Django 5.2.20, Pillow 13.0.0 in `.venv`.
- Current work: Phase 11 — Frontend V2 redesign, Verified on `phase/11-frontend`; UI-0–UI-5 complete. Local commits prepared; push/merge remain with the owner.
- Phases 01–10 are integrated into `main`; Phase 10 merged in PR #10 at `7abe2ec`.
- Git baseline: Phase 11 branch `phase/11-frontend` was created from clean, updated `main` at `7abe2ec`.

| Phase | Status | Evidence / remaining work |
|---|---|---|
| 01 Foundation | Integrated; initial verification partial | Check and 3 tests passed. Local server bind denied at that time. |
| 02 Database/admin | Integrated; verified at handoff | Six models and migrations; admin registrations; schema checks and 8 tests passed. |
| 03 Auth/authorization | Integrated; verified at handoff | Signup/login/logout, role groups, scope helpers, dashboards, superuser admin guard and inline operational user setup; 21 tests passed. Live browser check unavailable. |
| 04 Reporter portal | Implemented; ready with environment limitations | Reporter CRUD, visibility-aware lists, voting, search/pagination and protected issue evidence. Final full suite: 38 passed; focused ReporterPortalTests: 16 passed; system check and migration drift check pass; all listed migrations applied. Browser/visual check remains pending due prior loopback bind denial. |
| 05 Manual resolution | Implemented; ready with environment limitations | Admin manual routing, manager acknowledgement/severity review/assignment, worker start/completion, reporter verification, explicit rework and scoped protected evidence. Final full suite: 62 passed; 20 workflow tests and 4 manual-workflow HTTP tests passed; system check and migration drift check pass; all listed migrations applied. Live browser check remains pending due prior loopback bind denial. |
| 06 Cross-department collaboration | Implemented; ready with environment limitations | Multi-order routing, request/review workflows, scoped progress, multi-order rework coordination and safe deactivation guards are implemented. Full suite: 81 tests passed; `check`, migration drift check and `git diff --check` pass; all migrations applied. Live browser remains unverified due prior loopback bind denial. |
| 07 AI hybrid routing | Verified | Cloudflare Clef-flash is the only active classifier. Mocked automated tests pass; system and migration checks pass. Integrated real evaluation passed 20/20 calls and decisions, 10/10 clear direct routes, zero incorrect direct routes, 4/4 multi-department detections, 2/2 unrelated reviews and the safety case. Automatic routing remains disabled by default and was not enabled. Previous BART findings are retained at `docs/phase07_bart_historical_evaluation.md`. |
| 08 Duplicate prevention and community priority | Integrated on main | Phase 08 commits were pushed and merged in PR #8; verification evidence is recorded in the implementation log. |
| 09 Exception monitoring and analytics | Verified / ready with environment limitations | Admin and department-scoped monitoring/analytics are implemented. Focused suite: 14 passed; full suite: 129 passed; system, migration drift, showmigrations, compile and diff checks pass. Live browser check was not run because browser automation is unavailable and prior loopback binding was denied; Django Client covers role and dashboard behavior. Local commits are recorded in the Phase 09 log. |
| 10 Testing, UI polish, demo and viva | Verified / ready with environment limitations | Added guarded synthetic seeding, T01–T30 evidence mapping, demo script and small responsive/focus improvements. Fresh isolated install/migrate/seed/check/full suite passed; 135 tests passed and all migrations applied. Live browser/visual rehearsal remains unverified because of the documented environment limitation. |
| 11 Frontend experience V2 | Verified / ready | Three rendered concepts compared; resolution-atlas selected. Public/auth, Reporter/community, Super Admin, Manager, Worker, routing and verification UI rebuilt or refined. Synthetic Playwright journey completed route → acknowledge/assign → start/complete → reporter verify in `/tmp/resolveloop-frontend-review.sqlite3`; report closed there only. Focused public/reporter tests: 20 passed; final full suite: 136 passed; system check and migration drift check pass; all migrations applied. Screenshots reviewed across 1440, 1024, 768, 390 and 320px, and live browser workflows passed. Local commits: `e3b6def`, `b2fef97`, `be7a987`, `e937579`, `b73f292`; final documentation/evidence commit pending. `.gitignore` is a pre-existing user change and is excluded. |

## Important pending checks

- Earlier phase handoffs recorded a loopback bind restriction. It no longer applies in this environment: frontend V2 is being tested against Django at `127.0.0.1:8008` using an isolated synthetic SQLite database and Playwright. Older phase reports remain historical evidence; this does not retroactively change their recorded checks.
- The approved provider decision D-004 supersedes BART. The integrated 20-case gate passed; both AI environment flags still default to false, and no local enablement was made. Use only synthetic non-sensitive data for real provider verification; private and critical reports must not be transmitted.
- Phase 07 final automated evidence: 98 tests passed; focused AI suite 17 passed; `check` passed; migration dry-run reported no changes; all listed migrations applied. Integrated report: `docs/evaluations/clef_integrated_20261210_151149.json`; detailed result: `docs/phase07_clef_evaluation.md`.
- Phase 07 local commits: `f8707b0` (classifier implementation and tests), `2c22d5d` (specifications, decision and evaluation evidence). No push or merge performed.
- Sourced `.env` configuration smoke confirmed both AI flags false, Clef-flash model selected, and both Cloudflare credential settings loaded by Django; values were not displayed.
- Live browser/visual verification was not run for this provider change; Django request tests cover issue creation and privacy fallback. Environment-specific browser/server availability remains unverified.
- Canonical project state is maintained at `docs/PROJECT_STATE.md`.
- Phase 08 is integrated in PR #8 at `7a78fae`; phase commits `681db37`, `d638674` and `c6001e6` are on its branch.
- Phase 09 merged in PR #9 at `de5b8fb`; its phase commits remain on `phase/09-monitoring` and `origin/phase/09-monitoring`.
- Phase 10 branch `phase/10-demo` and commits `2d62eb4`, `8f02d50`, `5589507`, `841e513`, `20d24be`, `d464bf0` were pushed and integrated in PR #10 at `7abe2ec`.
- Phase 11 V1 implementation commits on `phase/11-frontend`: `966f934` (shared/public experience), `f0c637f` (role workflows); V1 visual direction is superseded. V2 commits: `e3b6def` (approved direction/governance), `b2fef97` (visual system/public shell), `be7a987` (reporter lifecycle), `e937579` (role workspaces), `b73f292` (updated public-copy test). The final docs/evidence commit is recorded in the implementation log after creation.
- Phase 10 acceptance evidence and walkthrough: `docs/test_report.md` and `docs/demo_script.md`. Synthetic seeding is `python manage.py seed_demo`; it refuses existing data and prints generated local credentials only once.
- The V3.1 plan, shared contract and master index are absent from the current tree after `3eca584`; approved versions were read from `3eca584^` in Git history before implementation. The local numbered Phase 09 plan remains ignored by Git.
