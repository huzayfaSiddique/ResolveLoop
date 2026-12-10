# ResolveLoop — Phase 10 — Integration testing, UI polish, demonstration and viva

**Product:** ResolveLoop | **Tagline:** Issues In. Solutions Out. | **Repository / project root:** `resolveloop` | **Issue references:** `RL-0001` (primary-key based).

**Dependency:** all previous phases. **Goal:** reproducible installation and demonstrable workflows, not new features. All seven lecture files are the foundation; automated Django tests, fixtures and transaction checks extend them.

## Deliverables and files

`issues/tests.py` / tests package, `accounts/tests.py`, `issues/management/commands/seed_demo.py`, `README.md`, `docs/demo_script.md`, `docs/viva_guide.md`, `docs/test_report.md`, optional screenshots, `static/css/style.css` refinements, final requirements. Keep seed demo command idempotent or explicitly refuse to run against non-demo data. No actual personal data or secrets. No production deployment promised.

## Step 1 — Reproducible demo dataset

Set up four departments: IT, Electrical, Mechanical, Facilities; meaningful descriptions for classifier labels, active category examples. One admin, one manager and at least one worker per department (two IT workers to show manual assignment), two reporters. Create profile/group membership, available/unavailable example. Use clearly synthetic usernames. Password supplied at command invocation/environment or generated locally and shown only to operator; never commit real credentials or use insecure demo defaults in production. Seed valid relationships and status transitions; use workflow functions for ordinary operations. For intentionally old records use controlled test/demo fixture timestamps, not production bypass. Include: pending admin review, open IT task, multi-dept AC case with one completed, rejected resolution, overdue order, pending transfer/collaboration, visible and private reports. Keep sample photos non-sensitive or generated placeholder images only.

## Step 2 — Regression test matrix

Use Django TestCase and Client, mock classifier adapter in normal tests, temporary MEDIA_ROOT and actual valid small test image/PDF byte fixtures. Record each test result; add integration tests across phases rather than merely repeating manual UI. Use independent user sessions or force_login for role checks. Include representative CSRF-enforced Client. Verify DB state and audit, not just response status.

| ID | Scenario | Pass condition |
|---|---|---|
| T01 | Fresh install/migrations | All schema applies, check passes, no migration drift |
| T02 | Registration/auth/logout | Reporter only, password hashed, POST logout |
| T03 | Role escalation attempts | No user may assign own privileged role |
| T04 | Department isolation | Manager cannot see/mutate unrelated private orders |
| T05 | Worker isolation | Worker cannot start/complete another assignment |
| T06 | Public/private directory | No private leaks in search, suggestions, counts or files |
| T07 | CRUD + form validation | Owner edit only pending; eligible admin delete only |
| T08 | Optional/invalid evidence | Blank allowed; invalid size/type rejected; checked media served |
| T09 | Voting | One vote/account, owner blocked, frozen while awaiting/closed |
| T10 | Duplicate detection | Match same asset; distinct location/asset allowed; no auto merge |
| T11 | Manual routing | Full issue lifecycle passes without AI |
| T12 | AI direct | Real evaluation gate documented; mock policy creates only one unassigned order |
| T13 | AI fallback and privacy | Ambiguous/multiple/invalid/unavailable/critical/private goes manual; private and critical reports trigger no external request |
| T14 | Assignment | Only eligible worker, acknowledgement/deadline enforced |
| T15 | Transition guards | No completion before start, repeated POST doesn't overwrite timestamps |
| T16 | Single-order completion | Parent awaiting verification; reporter only closes |
| T17 | Multi-order completion | 1 of 2 insufficient; 2 of 2 eligible, no pending requests |
| T18 | Transfer | Old cancelled, replacement created, prior history preserved |
| T19 | Collaboration | Additional order, original retained; pending request blocks closure |
| T20 | Capacity | No unrelated transfer; admin decision recorded |
| T21 | Rejection/rework | Reason required; selected orders reset, others preserved |
| T22 | Zero/cancelled orders | Cannot enter awaiting verification |
| T23 | Dynamic priority | Component formula, cap, critical override, stable rank |
| T24 | Exceptions | Correct thresholds, no GET mutation, closed/completed excluded |
| T25 | Analytics | Distinct global parent, correct counts, zero-safe and missing durations |
| T26 | Security | CSRF missing rejected; tampered IDs, GET actions, private files denied |
| T27 | Navigation | Named URLs, search/filter/page query retention, empty states |
| T28 | Audit | Actor/timestamp/reason retained; no arbitrary history edit |
| T29 | Deactivation | Cannot silently strand active work or remove active manager |
| T30 | Model unavailability | Manual workflow still fully usable, feature status honest |

For real AI run separate Phase 07 integrated evaluation using the production adapter and record actual provider/model/runtime/thresholds/results. Mock HTTP in ordinary tests; test missing credentials, authentication, rate limits, timeouts, malformed/missing/invalid scores, dynamic department questions, safety, single-department margin and private-report transmission prevention. Do not label mock results as AI accuracy. For local SQLite, test repeated/stale POST and transaction rollback; do not claim multi-user production concurrency certification.

## Step 3 — Commands and clean installation test

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python manage.py showmigrations
```

Verify README from a separate fresh working copy/test DB, not by deleting the team's real database. Install core requirements, set env, migrate, setup roles, seed demo or create superuser, run server. AI setup optional and separately documented. Confirm templates/static paths, protected media behavior and no credentials/media/db committed. Record command output and date in test_report.md. If any mandatory test fails, fix or report blocker; do not certify complete. UI polish only after functional gates.

## Step 4 — UI polish checklist

Consistent role sidebar, clear page titles, breadcrumbs and references; readable cards/table, mobile-friendly layout, keyboard focus and form labels; status text not color alone; clear assignment/start/complete/verify buttons only when valid; optional evidence placeholders; validation errors next to inputs; flash messages; safe empty states; pagination preserving filters. Admin/manager show priority and exception badges, worker simple assigned work, reporter community board and own reports. No fancy JS or chart library required. Avoid breaking template inheritance. Check login/logout, mobile width, invalid form and 403/404 flows.

## Step 5 — Live presentation (suggested 7–10 minutes, rehearsal required)

1. Explain project problem: routing, coordination, priority, oversight. Show organization configuration and role hierarchy.
2. Reporter A submits visible “Computer 12 won't boot in Lab 3”; demonstrate real AI direct route if evaluation passed, otherwise clearly explain manual fallback and actual classifier limitation. No picture required.
3. Reporter B browses board, attempts similar report, joins existing; repeat click doesn't inflate; score rises. Show different computer remains separately reportable.
4. IT manager acknowledges and manually assigns worker; show workload count. Worker starts, completes with remarks, optional image. Parent awaiting verification. Reporter accepts → Closed.
5. Admin reviews AC issue, creates Electrical and Mechanical work orders. Show manager dashboards. Complete one: unresolved. Complete second: awaiting verification. Reporter rejects one aspect with reason; admin reworks only relevant order, completes then accepts.
6. Show existing delayed/overdue item, pending collaboration and priority boards. Demonstrate manager restricted to department and Super Admin sees all. Show basic analytics and activity history.
7. Conclude with four differentiators and explicit scope limits. No claim of world-first uniqueness or production readiness.

## Step 6 — Viva guide

Prepare a short section for every lecture source:

| Source | What each member must explain |
|---|---|
| Lab 01 | MVT, config/apps, venv, URLs and request/response |
| Lecture 02 | Render/context, DTL, inheritance, include, static assets |
| Lecture 03 | Models, migrations, admin, ORM, FK, related_name, query counts |
| Lecture 04 | GET vs POST, CSRF, ModelForm vs Form, validation, PRG, update/delete |
| Lecture 05 | User, sessions, groups, login_required, permissions and ownership |
| Lecture 06 | Generic CBVs, as_view, mixins, get_queryset/form_valid/get_context_data, pagination |
| Lecture 07 | ImageField/FileField, upload paths, multipart, validation, optional evidence and protected access extension |

For each custom function in workflow.py/intelligence.py/ai_utils.py write: inputs, role, preconditions, steps, DB writes, output, failure path, associated URL/test. Trace two full examples by opening actual code, not just explaining diagram. Explain extensions separately: OneToOne/M2M, difflib, time arithmetic, classifier score policy, explicit atomic writes and FileResponse. Each member practices manual routing, verification and why AI is advisory.

## Final release gate

- All mandatory tests pass or documented failures are explicitly acknowledged; unresolved critical security/closure bugs block demo certification.
- Fresh setup instructions actually tested; fixtures reproducible and non-sensitive.
- AI status documented (real enabled after gate, suggestions only, or unavailable/manual fallback).
- No new feature beyond scope. Optional chart/timing polish may be deferred.
- Final README, demo script, viva guide and test report present. Commit suggestion `phase-10-demo`.

The project is a course MVP, not a production-ready emergency system, HR tool or multi-tenant platform. Final development time and classifier performance must be reported from actual testing, not estimates.
