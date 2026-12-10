# ResolveLoop — Phase implementation package

**Product:** ResolveLoop | **Tagline:** Issues In. Solutions Out. | **Repository / project root:** `resolveloop` | **Issue references:** `RL-0001` (primary-key based).

**Version:** 3.1 phase execution edition | **Status:** Plans only; no application code or classifier has been executed.

This package expands the locked `ResolveLoop_Implementation_Plan_v3.1.md` (included in this archive). It does not add major product features. The ten phase files are separate implementation tickets for the team or a coding agent. Read this index and `00_Shared_Implementation_Contract.md` before each phase; read only the relevant lecture sources for the task. The course source files retain their original names and are available in the project, not duplicated here.

## Product objective

A single configurable organization receives issues, finds possible duplicates, routes straightforward complaints via AI to department managers, sends uncertain cases to the Super Admin, supports one or multiple departmental work orders, assigns workers manually, prioritizes using severity/impact/age, and closes issues only after reporter verification. Management sees exceptions and basic statistics. Evidence is optional; completion and rejection remarks are mandatory.

## Execution order

| Phase | File | Dependency | Exit deliverable |
|---|---|---|---|
| 01 | [Project foundation](01_Project_Foundation.md) | None | Running Django project and shared UI |
| 02 | [Database and admin](02_Database_and_Admin.md) | 01 | Six custom models and migrations |
| 03 | [Authentication and authorization](03_Authentication_and_Authorization.md) | 02 | Four roles with backend restrictions |
| 04 | [Reporter portal](04_Reporter_Portal.md) | 03 | CRUD, visibility, voting and protected media |
| 05 | [Manual resolution](05_Manual_Resolution_Workflow.md) | 04 | Complete manual issue lifecycle |
| 06 | [Cross-department collaboration](06_Cross_Department_Collaboration.md) | 05 | Multiple orders, requests and combined resolution |
| 07 | [AI hybrid routing](07_AI_Hybrid_Routing.md) | 06 | Real classifier tested or explicit manual fallback |
| 08 | [Duplicate detection and priority](08_Duplicate_Detection_and_Priority.md) | 04–07 | Community intake review and priority boards |
| 09 | [Exceptions and analytics](09_Exception_Monitoring_and_Analytics.md) | 05–08 | Read-only scoped monitoring and statistics |
| 10 | [Testing and demonstration](10_Testing_and_Demonstration.md) | 01–09 | Repeatable demo, regression tests and viva guide |

## Coding-agent instructions (apply to every phase)

1. Inspect repository, Git status, existing migrations and previous phase acceptance results. Do not overwrite working code, reset the repository, or change the locked architecture without a documented reason.
2. Implement only the current phase. Preserve existing URLs, model contracts and permissions. Use ordinary Django forms, generic CBVs, FBVs and small functions. No scaffolding that pretends unimplemented behavior works.
3. Add tests with the feature, including negative authorization tests. Run `python manage.py check`, `python manage.py makemigrations --check --dry-run` (after models exist), and `python manage.py test`. Run browser smoke tests when a UI is added. Never claim a test passed without executing it.
4. Stop at the gate if required checks fail; report the actual failure, commands, changes and fix needed. Keep manual routing operational even if classifier setup fails. An AI feature marked blocked is not a completed AI feature.
5. Document changes in `README.md` and a phase log (e.g., `docs/progress/phase-XX.md`): files changed, migrations, commands, test counts/results, known gaps, how to demo, and 3–5 viva points. Make a small Git commit if working in a repository and authorized to commit. Never push or deploy without authorization.
6. Before handing off, review acceptance criteria and do not start the next phase automatically. If another teammate is working, coordinate ownership of models/migrations and shared functions.

## Suggested team split

Once phase 02 contracts are agreed: one teammate owns schema/auth/workflow (02,03,05,06); another owns reporter/forms/templates (04); another can perform classifier smoke test independently and later implement 07–08; another handles fixtures, tests and dashboard UI (09–10). Merge by dependency order; not all work can run in parallel. If fewer teammates, combine tracks. One person reviews migrations and state changes.

## Schedule and scope cuts

Day 1 target: phases 01–05. Day 2 target: phases 06–10. Early classifier smoke test may run independently during foundation. The previous plan's approximately 17–25 person-hours is optimistic; integration and tests may exceed it. Do not sacrifice correctness to meet the estimate. Defer charts, image resizing, advanced timing analytics and cosmetic polish first. Never cut authorization, private file access, manual fallback, work-order completion guards or tests of those rules. If classifier unavailable, show manual routing and label mock tests honestly.

## Locked decisions and detailed clarifications

- Cloudflare Workers AI `@cf/cloudflare/clef-flash` is the sole approved classifier, using independent `noul` questions through the Phase 07 adapter. Hosted inference is limited to organization-visible, noncritical reports; AI and automatic routing stay OFF by default, and automatic routing requires the integrated evaluation gate. No alternate provider or training.
- Keep six custom models and two apps. Phase 02 explicitly adds `awaiting_verification_at` to Issue and an optional `evidence` ImageField to IssueUpdate to implement existing timing and historical evidence requirements without extra models. Proposed field lengths, named URL identifiers and exact data contracts are clarified in the shared contract. These are implementation choices, not new user-facing features.
- Use a single issue owner for final verification; no delegated verification or automatic closure. Reports are private by default as a conservative design choice; users can explicitly choose organization-visible for community reporting. Signup is demo-only. Protect evidence by object permission, no raw media serving.
- All status changes happen through explicit functions, with audit history and transaction boundaries; dashboard reads never mutate data.
- No intelligent worker recommendation, skill ranking, AI repair advice, historical solution retrieval, multi-tenant architecture, task dependency engine, scheduler or real-time chat.

## Source precedence

The included V3.1 plan is the product baseline. The shared contract and phase files refine implementation details; if a real inconsistency is found, record it and prefer the locked product rules rather than silently widening scope. The seven lectures are the basis for Django techniques; AI, object-level file serving, detailed OneToOne/M2M, transactions and automated testing are clearly marked extensions. This package contains plans, not finished implementation or verified runtime performance.
