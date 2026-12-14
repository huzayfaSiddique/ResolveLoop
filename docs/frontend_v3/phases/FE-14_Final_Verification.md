# FE-14 — Browser verification, refinement and final demonstration

**Outcome:** Demonstrate first-class visual quality with actual evidence and working backend features. Dependencies: core packages implemented. Continue authorized fixes without routine UI approval stops. No fabricated screenshots or test results.

## Test sequence
1. Run existing Django checks, migration consistency (`python manage.py makemigrations --check --dry-run`), focused tests and complete regression suite using actual venv. Normal AI tests use mocks, never burn real API credits by default. No schema change expected. Record commands, counts, errors and untested requirements. If an existing backend defect blocks UI, report it and use approved minimal fix only where authorized; do not rewrite backend.
2. Use actual local server and existing browser capability/Playwright. Run with isolated synthetic accounts/data. Check network/console, CSS/JS load, 404, broken navigation, duplicate event listeners, browser history, slow/offline and session expiry. Inspect screenshots themselves (not only DOM). Use sizes and visual rubric from shared standard. Compare reference to implementation; make targeted fixes and retest. Three evidence-based repair attempts maximum per unresolved defect; separate independent visual adjustments allowed. If browser/Git unavailable report limitation and manual verification steps; don't bypass sandbox.
3. Verify the following matrix with actual evidence (automated tests + browser where available):

| ID | Journey | Expected |
|---|---|---|
| V01 | Login, logout POST, role nav | Correct route/permissions; no fake auth |
| V02 | Reporter valid issue + optional image/PDF | Actual save, safe preview, feedback |
| V03 | Invalid form/file | Server errors, no unintended write |
| V04 | Duplicate join and continue | Actual safe choices, no forced merge |
| V05 | Vote/unvote/repeated POST | Correct count/priority, no inflation |
| V06 | Private issue and critical report | Manual review, no unauthorized inference |
| V07 | AI direct route and fallback | Actual stored reason/score; no repeat inference from UI |
| V08 | Admin manual route to two depts | Real nodes/orders and parent board state |
| V09 | Manager acknowledge/assign | Eligible own dept worker, deadline and audit |
| V10 | Worker mobile start/complete | Correct status, required remarks, optional evidence |
| V11 | One of two orders complete | Parent remains active, collaboration 1/2 |
| V12 | All orders complete, pending request | Not eligible to verify, blocker displayed |
| V13 | Approved collaboration/transfer | Added/replacement order, history preserved |
| V14 | Awaiting verification | 100% work, parent loop open |
| V15 | Reporter accepts | Parent genuinely closed, final loop animation |
| V16 | Reporter rejects/rework | Reason, reopened lane, selected orders reset only |
| V17 | Unauthorized direct URLs/POST/evidence | Denied; no data exposure or mutation |
| V18 | Filters, pagination, inspector and Back | Correct scopes, counts, history, stale reads handled |
| V19 | Command palette | Correct authorized results, keyboard and mobile |
| V20 | Exception and analytics views | Real scoped counts, actionable links, no writes |
| V21 | Empty/long/many records, cancelled | Honest labels and stable layout |
| V22 | JS disabled and failed fetch | Core links/forms usable; no false success |
| V23 | Theme/reduced motion/zoom/keyboard | Usable, accessible where implemented |
| V24 | Desktop/tablet/mobile screenshots | No clipping or unintended body overflow; reference comparison |

4. Final presentation story (use synthetic records): report complex issue → show real AI/manual reason → admin routes two departmental tasks → manager assigns → worker completes → board/loop/explorer update → all work complete but awaiting reporter → reporter verifies → timeline and analytics reflect actual data. Include one exception and priority/vote change. Do not fake a live AI result or pretend asynchronous refresh means continuous real-time monitoring.
5. Clean obsolete CSS/JS only after verifying all references. Retain working routes, forms, backend and access checks. Record asset licenses. Review Git diff, make small meaningful commits and authorized pushes when available. No destructive reset or unauthorized remote operations.

## Final handover
Report: selected design reference and reasons; capability matrix completion; packages verified vs implemented/unverified/deferred; actual screenshot paths per role/viewport; observed issues and fixes; test commands/results and failed/untested cases; backend files touched and justification; AI/permission/schema preservation; known limitations; Git status; short student-friendly explanation of template inheritance, SVG loops, DOM events, fetch, server-side validation and CSS layout. Update actual state/decisions/log/viva docs. Never declare first-class or complete purely from code generated or self-rating. All essential workflows and visual gates must pass or be explicitly unverified/blocked.
