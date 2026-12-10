# ResolveLoop — Project state

**As of:** 2026-12-11

- Product baseline: V3.1. Governance: AGENTS.md v1.2; phase-wise approval and handover rules apply.
- Runtime: Python 3.14.4, Django 5.2.20, Pillow 13.0.0 in `.venv`.
- Phases 01–07 are integrated into `main`; Phase 08 duplicate prevention and community priority is in progress on `phase/08-priority`.
- Git baseline: local `main` fast-forwarded from `origin/main` to `3eca584`; current Phase 08 branch was created from that baseline. Phase 07 is integrated.

| Phase | Status | Evidence / remaining work |
|---|---|---|
| 01 Foundation | Integrated; initial verification partial | Check and 3 tests passed. Local server bind denied at that time. |
| 02 Database/admin | Integrated; verified at handoff | Six models and migrations; admin registrations; schema checks and 8 tests passed. |
| 03 Auth/authorization | Integrated; verified at handoff | Signup/login/logout, role groups, scope helpers, dashboards, superuser admin guard and inline operational user setup; 21 tests passed. Live browser check unavailable. |
| 04 Reporter portal | Implemented; ready with environment limitations | Reporter CRUD, visibility-aware lists, voting, search/pagination and protected issue evidence. Final full suite: 38 passed; focused ReporterPortalTests: 16 passed; system check and migration drift check pass; all listed migrations applied. Browser/visual check remains pending due prior loopback bind denial. |
| 05 Manual resolution | Implemented; ready with environment limitations | Admin manual routing, manager acknowledgement/severity review/assignment, worker start/completion, reporter verification, explicit rework and scoped protected evidence. Final full suite: 62 passed; 20 workflow tests and 4 manual-workflow HTTP tests passed; system check and migration drift check pass; all listed migrations applied. Live browser check remains pending due prior loopback bind denial. |
| 06 Cross-department collaboration | Implemented; ready with environment limitations | Multi-order routing, request/review workflows, scoped progress, multi-order rework coordination and safe deactivation guards are implemented. Full suite: 81 tests passed; `check`, migration drift check and `git diff --check` pass; all migrations applied. Live browser remains unverified due prior loopback bind denial. |
| 07 AI hybrid routing | Verified | Cloudflare Clef-flash is the only active classifier. Mocked automated tests pass; system and migration checks pass. Integrated real evaluation passed 20/20 calls and decisions, 10/10 clear direct routes, zero incorrect direct routes, 4/4 multi-department detections, 2/2 unrelated reviews and the safety case. Automatic routing remains disabled by default and was not enabled. Previous BART findings are retained at `docs/phase07_bart_historical_evaluation.md`. |
| 08 Duplicate prevention and community priority | Verified / ready with environment limitations | Duplicate suggestion review, deterministic priority scoring, and scoped admin/manager/worker priority displays implemented. Focused suite: 17 passed; full suite: 115 passed; system check/migration drift/compile/diff checks pass. Live browser check not repeated because loopback binding was previously denied and no browser tool is available. Local commits recorded in Phase 08 log. |
| 09–10 | Pending | Await Phase 08 handover and approval of the next phase plan. |

## Important pending checks

- A live server bind previously failed with `[Errno 1] Operation not permitted`; browser/visual verification remains unverified. Use Django's test client for functional request coverage.
- The approved provider decision D-004 supersedes BART. The integrated 20-case gate passed; both AI environment flags still default to false, and no local enablement was made. Use only synthetic non-sensitive data for real provider verification; private and critical reports must not be transmitted.
- Phase 07 final automated evidence: 98 tests passed; focused AI suite 17 passed; `check` passed; migration dry-run reported no changes; all listed migrations applied. Integrated report: `docs/evaluations/clef_integrated_20261210_151149.json`; detailed result: `docs/phase07_clef_evaluation.md`.
- Phase 07 local commits: `f8707b0` (classifier implementation and tests), `2c22d5d` (specifications, decision and evaluation evidence). No push or merge performed.
- Sourced `.env` configuration smoke confirmed both AI flags false, Clef-flash model selected, and both Cloudflare credential settings loaded by Django; values were not displayed.
- Live browser/visual verification was not run for this provider change; Django request tests cover issue creation and privacy fallback. Environment-specific browser/server availability remains unverified.
- Canonical project state is maintained at `docs/PROJECT_STATE.md`.
- Phases 01–07 are integrated on `main`; Phase 08 remains on `phase/08-priority` until the user pushes and merges it.
- Phase 08 changed `README.md`, this state file, `docs/IMPLEMENTATION_LOG.md`, `docs/VIVA_GUIDE.md`, `issues/forms.py`, `issues/intelligence.py`, `issues/views.py`, three role dashboard templates, the duplicate-review template, `issues/test_phase08.py`, and one Phase 07 test fixture. No migrations or dependencies were added.
- Phase 08 branch: `phase/08-priority`, based on integrated `main` at `3eca584`. No push or merge was performed; user will push and merge.
- Phase 08 commits: `681db37` (implementation/tests), `d638674` (documentation handover).
- Before Phase 09 implementation, recover the authoritative V3.1 specification, shared contract and master index: these files are absent from the current checkout. The local numbered Phase 09 plan is available but ignored by Git, so do not treat it as a tracked source of truth.
