# ResolveLoop — Project state

**As of:** 2026-12-10

- Product baseline: V3.1. Governance: AGENTS.md v1.2; phase-wise approval and handover rules apply.
- Runtime: Python 3.14.4, Django 5.2.20, Pillow 13.0.0 in `.venv`.
- Phases 01–06 are integrated into `main`; Phase 07 AI Hybrid Routing is in progress.
- Git baseline: `origin/main` at `1bcc80d` (merged Phase 01–06). Current branch: `phase/07-ai-routing`. Phase 06 was merged by the user.

| Phase | Status | Evidence / remaining work |
|---|---|---|
| 01 Foundation | Integrated; initial verification partial | Check and 3 tests passed. Local server bind denied at that time. |
| 02 Database/admin | Integrated; verified at handoff | Six models and migrations; admin registrations; schema checks and 8 tests passed. |
| 03 Auth/authorization | Integrated; verified at handoff | Signup/login/logout, role groups, scope helpers, dashboards, superuser admin guard and inline operational user setup; 21 tests passed. Live browser check unavailable. |
| 04 Reporter portal | Implemented; ready with environment limitations | Reporter CRUD, visibility-aware lists, voting, search/pagination and protected issue evidence. Final full suite: 38 passed; focused ReporterPortalTests: 16 passed; system check and migration drift check pass; all listed migrations applied. Browser/visual check remains pending due prior loopback bind denial. |
| 05 Manual resolution | Implemented; ready with environment limitations | Admin manual routing, manager acknowledgement/severity review/assignment, worker start/completion, reporter verification, explicit rework and scoped protected evidence. Final full suite: 62 passed; 20 workflow tests and 4 manual-workflow HTTP tests passed; system check and migration drift check pass; all listed migrations applied. Live browser check remains pending due prior loopback bind denial. |
| 06 Cross-department collaboration | Implemented; ready with environment limitations | Multi-order routing, request/review workflows, scoped progress, multi-order rework coordination and safe deactivation guards are implemented. Full suite: 81 tests passed; `check`, migration drift check and `git diff --check` pass; all migrations applied. Live browser remains unverified due prior loopback bind denial. |
| 07 AI hybrid routing | Blocked — release gate failed | Full precision BART and isolated CPU int8 BART both completed the 20-case real evaluation. Full precision: 3/10 clear direct routes, 4 incorrect direct routes. Int8: 2/10 clear direct routes, 4 incorrect direct routes. Both had zero inference errors; both failed the gate. Automatic routing remains disabled. Details and per-case JSON reports are in `docs/phase07_ai_evaluation.md`. |
| 08–10 | Pending | Continue in dependency order after Phase 07 real-inference blocker is resolved and each next phase plan is approved. |

## Important pending checks

- A live server bind previously failed with `[Errno 1] Operation not permitted`; browser/visual verification remains unverified. Use Django's test client for functional request coverage.
- Phase 07 evaluations ran locally with full precision and int8 BART, but both failed the documented gate. Review the false direct routes before any further change. Keep both AI environment flags false; no hosted service was used and no int8 production integration was made.
- `.gitignore` keeps project state and implementation docs versioned.
- Phases 01–06 are integrated on `main`; Phase 07 is on its phase-specific branch.
