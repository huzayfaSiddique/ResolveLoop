# Implementation log

## Phase 01 — Project foundation

- Added `config`, `accounts`, `issues`; configured SQLite, timezone, template/static/media paths, local environment variables and standard Django middleware/apps.
- Added named home/about/health routes, FBV home and `TemplateView` about, shared navbar/sidebar/messages, public templates and responsive CSS.
- Added setup/dependency files and three public-page tests.
- Course mapping: Lab 01 MVT, venv, project/apps and routing; Lecture 02 context, inheritance/includes, DTL, named URLs and static files; Lecture 06 `TemplateView`.
- Environment: Python 3.14.4, Django 5.2.20, Pillow 13.0.0.
- Verification: `python manage.py check` passed (no issues); `python manage.py migrate` applied built-in migrations; `python manage.py showmigrations` showed built-ins applied and no custom model migrations; `python manage.py test` passed 3 tests.
- Not run: browser smoke/static URL request; Git review/commit unavailable because `.git/` is empty. No deployment or production security claims.
- Follow-up: attempted `.venv/bin/python manage.py runserver 127.0.0.1:8000`; failed before serving with `[Errno 1] Operation not permitted` (environment loopback bind restriction). Acceptance remains partial.

## Phase 02 — Database and admin

- Added the six contracted models across `accounts` and `issues`, with relationships, status choices, timestamps, upload path helpers, ordering, string representations and category uniqueness constraint.
- Registered all models with searchable/filterable admin views. Workflow records are inspection-only in admin to prevent state changes outside later workflow functions.
- Created `accounts/0001_initial.py` and `issues/0001_initial.py`; applied them to the local SQLite database.
- Verification: `manage.py check` passed; `makemigrations --check --dry-run` reported no changes; 8 model/page tests passed. `showmigrations` was run during migration verification.

## Phase 03 — Authentication and authorization

- Added Reporter-only public signup, built-in login and POST logout, role group setup command, role and department helpers, role dashboard routes, and query scopes for visible issues, accessible issues and work orders.
- Restricted `/admin/` to active superusers via middleware. Added signup/login/dashboard templates and authenticated navigation.
- Verification: `manage.py setup_roles` succeeded; `manage.py check` passed; migration drift check passed; 19 tests passed, including role injection and access-scope tests.
- Remaining Phase 03 work: validated operational-account configuration through admin; full dashboard login journey and visual browser check unavailable because local server binding is denied.
- Follow-up: operational account configuration added to Django UserAdmin with profile inline, exactly-one-role validation and active-department validation for managers/workers; profiles cannot be independently added or deleted. `manage.py check`, `makemigrations --check --dry-run`, and full test suite pass (21 tests).
- Git follow-up: inspected working tree and staged-file candidates. `git switch -c phase/01-foundation` was denied because the execution sandbox makes `.git/` read-only. An explicit `require_escalated` attempt was rejected by tool policy (`sandbox_approval: false`); no files were staged and no Git refs/history were changed. Local commit commands are provided in the handoff.
- Later Git follow-up: session permissions changed to full access. Created local branches `phase/01-foundation`, `phase/02-database-admin`, and `phase/03-auth-authorization`, with commits `0bf7104`, `094d69f`, and `a04d310`. Final Phase 03 checks passed before commit. No push performed; `main` remains at `2263d34`.

## Phase 04 — Reporter portal, community board and protected evidence

- Started from the updated integrated `origin/main` (`e1adef9`) on `phase/04-reporter-portal`; no existing working-tree changes were present at branch creation. Phases 01–03 are now integrated via the user's GitHub merges.
- Added an allowlisted `IssueForm` with trimmed required text, active-category selection, upload extension/content validation and 5 MiB limits. Creation sets owner, pending-review/manual-review state and unconfirmed severity on the server, then writes the creation event atomically.
- Added community, own-report and affected-report lists; valid search filters, 10-item pagination with preserved filters, issue details, pre-routing owner edits, tightly eligible admin deletion, and idempotent POST/CSRF community voting.
- Added object-scoped evidence serving for uploaded issue photos and PDFs; issue uploads have opaque storage names and no raw media URL route. Public reports permit other authenticated members to see report evidence. Private reports remain scoped to their owner and relevant authorized roles.
- Updated role scopes so cancelled work orders do not grant operational issue/order access. Report edit eligibility is rechecked inside a transaction and excludes pending requests. Vote eligibility and changes run together in a transaction.
- Course mapping: Lecture 04 ModelForms, validation, CSRF, POST/Redirect/GET; Lecture 05 authentication and ownership; Lecture 06 generic views, querysets and pagination; Lecture 07 file validation and protected delivery (object-scoped delivery is a security extension to the lecture's development-only media example).
- Final verification: `.venv/bin/python manage.py check` passed with no issues; `makemigrations --check --dry-run` reported no changes; `showmigrations` showed every listed migration applied; `manage.py test issues.tests.ReporterPortalTests` passed 16 tests; full `manage.py test` passed 38 tests; `git diff --check` passed. Test-client requests cover privacy, CRUD, CSRF, voting including awaiting-verification rejection, uploads including missing/unknown evidence, and pagination.
- Live browser check remains pending because the earlier loopback bind attempt failed with `[Errno 1] Operation not permitted`; test-client coverage is the substitute and does not establish visual/network behavior.
- No schema or dependency changes. Commits: `7834ed1 feat: add reporter portal and protected evidence`; `c5f2102 test: cover vote and evidence boundary cases`; `f670e7c docs: record phase 04 reporter portal handoff`; a final docs-count update is committed separately. No push is authorized or performed.

## Phase 05 — Manual routing, assignment and resolution lifecycle

- Started after the user pushed and merged Phase 04. Fetched `origin/main` at `1a19790`, fast-forwarded local `main`, and created `phase/05-manual-resolution` from that baseline. Working tree was clean at branch creation.
- Approved scope: single-department manual routing, acknowledgement, worker assignment/execution, reporter verification and explicit rework. AI and cross-department collaboration remain out of scope.
- Added transactional workflow helpers in `issues/workflow.py` for admin routing, manager acknowledgement/severity review and assignment, worker start/completion, explicit parent synchronization, reporter verification, and selected-order rework. State/role checks and audit events live in these helpers rather than dashboard GETs.
- Added routing, severity review, assignment, completion, verification and rework forms; role-scoped admin, department-manager and worker dashboards; scoped work-order details; protected resolution/history evidence; and reporter-visible progress without internal task instructions. Added matching named POST routes and templates.
- Added role and object-scope checks, active/available same-department worker selection with assigned/in-progress counts, future deadline validation, required completion and rejection remarks, critical severity downgrade protection, self-assignment/self-verification prevention, stale/repeated-action checks, and retained historical completion evidence on rework.
- Course mapping: Lecture 03 ORM filters and relationships; Lecture 04 forms, validation, CSRF and PRG; Lecture 05 roles, authentication and object ownership; Lecture 06 querysets and generic-view/request flow concepts; Lecture 07 upload validation and protected evidence. Explicit transactional state-machine helpers and object-scoped file delivery are extensions needed by the product contract.
- Final verification: `.venv/bin/python manage.py check` passed; `makemigrations --check --dry-run` reported no changes; `showmigrations` showed every listed migration applied; full `.venv/bin/python manage.py test` passed 62 tests; focused `issues.test_workflow` plus `ManualWorkflowViewTests` passed 23 tests before the final self-assignment case; final full-suite run included all cases; `git diff --check` passed.
- Live browser/session smoke remains unverified due the prior loopback bind failure (`[Errno 1] Operation not permitted`). Django Client tests cover route, assignment, completion, verification, rework, CSRF and media access; they do not prove visual/live-network behavior.
- No migrations or dependency changes. Local commits: `87c1dfd feat: implement manual resolution workflow`; `246ed8a feat: add manual routing and resolution pages`; `8cd7ab5 fix: reject reporter work on own issue`. User will push and merge; no push performed by the agent.

## Phase 06 — Cross-department work orders and collaboration

- Started after the user pushed and merged Phase 05. Fetched `origin/main` at `5fff5d8`, fast-forwarded local `main`, and created `phase/06-cross-department-collaboration` from that baseline. Working tree was clean at branch creation.
- Approved scope: bounded multi-department routing, independent work-order progress, transfer/collaboration/capacity requests and decisions, and multi-order rework. No additional app/model or automated scheduling is planned.
- Extended `create_work_orders()` to validate all 1–10 department/task pairs before writing, reject exact duplicate pairs, save all required WorkOrders atomically and record one routing event per child. The route view now uses a standard Django formset and commits severity confirmation in the same transaction.
- Added transfer, collaboration and capacity request forms and transactional workflow helpers using the existing IssueUpdate audit model. Pending requests block parent verification; Super Admin review preserves the original request, records a separate decision, validates active department managers and applies the requested order effects exactly once.
- Added scoped manager request queues, admin review and all-order views, safe parent progress counts, reporter progress/evidence display without internal task text, and worker/manager aggregate counts. Cancelled transfer orders no longer grant their former department access.
- Restricted multi-order rework coordination to Super Admins and retained previous attempt evidence/timestamps in history. Django admin now prevents unsafe department, Worker and sole-Manager deactivation while active work remains.
- Updated HTTP and workflow tests for multi-route atomicity, duplicate handling, safe progress, transfer scope changes, role/admin guards and rework coordination. Updated README, project state and viva guide with the verified Phase 06 behavior.
- Added inline admin coverage preventing a Worker with active work from being made unavailable.
- Verification: `.venv/bin/python manage.py check` passed with no issues; `makemigrations --check --dry-run` reported no changes; `showmigrations` showed every listed migration applied; full `.venv/bin/python manage.py test` passed 81 tests; `git diff --check` passed. No migrations or dependencies were added.
- Not run: live server/browser smoke. A prior loopback bind attempt failed with `[Errno 1] Operation not permitted`; Django Client and automated tests provide the available functional substitute but do not prove visual or live-network behavior.
- Git: branch `phase/06-cross-department-collaboration`; commits `61ccbfd feat: add department collaboration workflow`, `2e36f0f feat: add cross-department request and progress views`, `c795cf7 docs: record phase 06 handoff` and `0d6f219 test: cover active assignment safeguards`. The user merged Phase 06 into `main` via PR #6 at `1bcc80d`.

## Phase 07 — AI classification and hybrid routing

- Started after Phase 06 was merged into `origin/main` at `1bcc80d`; fast-forwarded local `main` and created `phase/07-ai-routing` from that baseline.
- Added `issues/ai_utils.py` as a lazy adapter for `facebook/bart-large-mnli`. It sends only report title/description and active department name/description labels to local inference, adds a `none/unclear` label, caps input at 2,000 characters, rejects truncation, and validates the complete label set plus finite [0,1] independent scores. Expected model/dependency failures become safe manual-review results; unexpected programming errors remain visible.
- Added pure `decide_routing()` policy with the approved 0.85 top threshold, 0.65 runner-up ceiling, 0.20 margin, active manager eligibility, critical-review override and manual fallback. Automatic routing defaults off. `apply_ai_routing()` locks/rechecks a pending issue, records the result/reason, or creates one unassigned provisional order and `ai_direct` audit event. Stale reports are not rerouted.
- Course mapping: Lecture 04 form/request handling and POST/Redirect/GET; Lecture 05 authentication and server-side role checks. The pretrained zero-shot adapter is the approved Phase 07 extension and does not add a new model or app.
- Integrated inference after the report creation transaction commits. AI scores and explanations appear only in the Super Admin queue and manual routing page; reporters see no classifier details. Critical reports carry an urgent safety reminder. No public input can supply an AI result, department or routing method.
- Added a non-sensitive 20-case real evaluation runner and `docs/phase07_ai_evaluation.md`. No hosted inference or external text transmission was attempted. `requirements-ai.txt` records why dependency versions remain unpinned rather than claiming untested versions.
- Initial feasibility checkpoint: Python 3.14.4, Intel Core i7-1355U/12 logical CPUs, 1.9 GiB available RAM, 874 MiB free swap and no `torch` or `transformers` in `.venv`; real inference had not been attempted at that point. The follow-up results below supersede that initial unverified status. `nvidia-smi` was unavailable, so GPU support remains unverified.
- Application verification before real inference: `.venv/bin/python manage.py check` passed; `makemigrations --check --dry-run` reported no changes; `showmigrations` showed every listed migration applied; full `.venv/bin/python manage.py test` passed 94 tests; `scripts/evaluate_classifier.py --help`, compile check and `git diff --check` passed. The 13 AI tests use mocked adapter outputs; they are not classifier accuracy evidence.
- Live browser smoke remains unverified. A previous local server bind was denied (`Operation not permitted`); Django Client tests cover request/UI behavior but not visual/live-network behavior. No schema migration or production AI dependency was added.
- Git branch: `phase/07-ai-routing`; existing code commits are recorded in Git history. No push or merge was performed. Phase 07 remains blocked because the real evaluation release gate failed for both full precision and int8 variants.

### Phase 07 — Isolated CPU int8 feasibility follow-up (2026-12-10)

- Human approval was limited to a CPU int8 feasibility test. No production source, settings, dependency pins, thresholds or automatic-routing defaults changed. The comment-only `requirements-ai.txt` status was updated after the run.
- Installed the test stack in `/var/tmp/resolveloop-bart-int8-venv`: Python 3.14.4, PyTorch 2.15.0+cpu, Transformers 5.27.0, bitsandbytes 0.50.2, Accelerate 1.16.0, Django 5.2.20 and Pillow 13.0.0. Exact production AI dependency pins were not added because int8 integration was not approved and failed the gate.
- First attempted the temporary environment in `/tmp`; this host uses a RAM-backed `/tmp`, which consumed memory. Stopped before loading the model, moved the environment to disk-backed `/var/tmp`, and recovered available RAM. Hugging Face Xet then stalled; one fallback to the standard Hub download completed the 1.6 GiB checkpoint transfer in about five minutes.
- Int8 smoke inference completed. The single Wi-Fi complaint selected IT at 0.799, below the approved 0.85 threshold. The 20-case CPU int8 evaluation completed with zero inference errors, 2/10 correct clear direct routes and 4 incorrect direct routes; gate failed. Mean case latency 2.43 s; 55.46 s total including cached model load; max RSS 2,278,424 KiB.
- Ran the unchanged full precision project adapter against the same cases. All 20 inferences completed with zero errors, 3/10 correct clear direct routes and 4 incorrect direct routes; gate failed. Mean case latency 1.58 s; 32.35 s total; max RSS 1,849,308 KiB. Exit status 1 is the evaluation runner's expected indication that the release gate failed.
- Per-case evidence: `docs/phase07_ai_evaluation.json` (full precision) and `docs/phase07_ai_evaluation_int8.json` (isolated int8). Summary and method are in `docs/phase07_ai_evaluation.md`.
- Result: int8 did not improve the gate; in this run it used more peak RSS and was slower than the full precision adapter. Full precision also fails. No threshold adjustment or production int8 integration is justified by these results. Automatic routing remains disabled; Phase 07 remains blocked pending human review of the false direct routes and policy/evaluation implications.
- External requests were only for public model files; evaluation complaint texts are synthetic. No user complaint text, secrets, database or evidence were transmitted.
