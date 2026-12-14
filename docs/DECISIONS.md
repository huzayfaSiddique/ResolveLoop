# Decisions

## D-010 — Load local environment settings automatically and work on main

- **Context:** The owner asked for AI configuration to be ready when running `python manage.py runserver`, without sourcing `.env` manually, and directed that future changes be made on `main`.
- **Decision:** Load simple key/value settings from the repository-root `.env` during Django settings initialization, with already-exported process variables taking precedence. Keep `.env` ignored and never display its values. Use `main` as the working branch for subsequent repository changes.
- **Alternatives:** Keep manual shell export and phase branches; add a dotenv dependency; use a small standard-library loader and main.
- **Rationale:** Meets the requested one-command startup without a new package; `.env` remains local and secret values stay out of logs. The user explicitly directed work on main.
- **Consequences:** After one-time `.env` setup, Django commands load it automatically. AI inference still requires configured Cloudflare credentials and an eligible new report. AI flags in the file control behavior; unset flags remain false. No deployment, model or workflow-policy change.
- **Approval:** Explicit owner instruction in the conversation on 2026-12-14: “configurations done in such a way that i just do python manage.py runserver so automatically ai is being setup no need to run these extra commands plus now every change shoudl be done on main”.
- **Status:** Approved.

## D-008 — Super Admin may correct provisional severity during routing

- **Context:** Reporters provide an initial severity. The Super Admin's manual routing form only confirmed that value, although the owner expects the reviewer to correct it when the report supports a different severity.
- **Alternatives:** Keep confirmation-only behavior; calculate severity automatically; allow the Super Admin to select a reviewed severity during routing.
- **Decision:** Allow the Super Admin to select the reviewed severity during manual routing. Require a reason when it differs from the reporter's value, and require explicit confirmation before routing. Record any change in the internal audit history. Existing deterministic priority calculation continues to use the reviewed severity, community impact and age; severity itself is not automatically calculated.
- **Approval:** Explicit owner instruction in the conversation: “admin can change” (2026-12-14), referring to the Super Admin severity correction proposed immediately before this decision.
- **Consequences:** No schema, dependency, URL, role or AI policy change. The route form, workflow helper, frontend contract, tests and viva documentation must reflect the reviewed value and reason. The change reason is kept out of the Reporter-facing timeline.
- **Status:** Approved.

## D-001 — Continuous phase execution policy

- **Context:** The initial operating policy required human approval at each phase gate. The human later amended root `AGENTS.md` to authorize execution of the approved V3.1 scope through Phase 10 without separate phase approvals.
- **Alternatives:** Continue stopping at each phase; proceed through approved phases while preserving product and security requirements.
- **Decision:** Follow AGENTS.md v1.1 continuous execution amendment. This changes execution procedure only; it does not approve product scope changes.
- **Rationale:** Explicit human direction to continue work more freely and update the governance policy.
- **Approval:** Explicit in conversation on 2026-12-09; reflected in AGENTS.md v1.1.
- **Affected documents:** AGENTS.md, project state and implementation tracking.

## D-002 — Controlled phase execution policy

- **Context:** The human replaced AGENTS.md V1.1 with V1.2 on 2026-12-10.
- **Decision:** Follow V1.2: major phase plans require explicit approval; after a phase, report evidence and present the next plan without implementing it until approved. The earlier continuous authorization is superseded.
- **Approval:** Explicit human amendment in AGENTS.md V1.2.
- **Consequence:** Work stays within the currently approved phase; environment exceptions permit supported substitutes but do not mark unavailable checks passed.

## D-003 — Isolated CPU int8 BART feasibility test

- **Context:** The human asked whether the approved BART model could run with a 3 GiB memory budget, then explicitly approved an int8 feasibility test.
- **Decision:** Test CPU int8 BART in an isolated temporary environment against the existing Phase 07 evaluation set and routing policy. Do not change the production adapter, approved model, thresholds, AI dependencies or automatic-routing defaults as part of the test.
- **Rationale:** Measure real memory, inference behavior and the existing safety gate before considering any production integration.
- **Approval:** Explicit in conversation: “approve an int8 BART feasibility test” (2026-12-10). This authorizes the test only; production adoption remains unapproved.
- **Result:** Both int8 and full precision BART completed all 20 cases but failed the release gate. Automatic routing remains disabled. See `docs/phase07_bart_historical_evaluation.md` and its per-case reports.
- **Affected documents:** Phase 07 evaluation report, project state and implementation log. Product specifications and the shared contract are unchanged.

## D-004 — Replace BART with Cloudflare Clef-flash

- **Context:** BART full-precision and CPU int8 evaluations completed the 20-case set but failed the conservative Phase 07 gate. The human approved replacing that provider with Cloudflare Workers AI `@cf/cloudflare/clef-flash` and supplied existing standalone synthetic evaluation artifacts.
- **Previous provider:** Hugging Face `facebook/bart-large-mnli` through local Transformers/PyTorch inference; superseded. Its evaluation reports and model caches remain historical and are not deleted.
- **Decision:** Use Cloudflare Workers AI `@cf/cloudflare/clef-flash` as the only active classifier, with dynamic independent `noul` questions and Python deterministic routing. Use standard-library `urllib`, Bearer authentication, ten-second timeout, and no automatic retry. Preserve thresholds: department 0.85, margin 0.20, strong second 0.65, critical safety 0.50.
- **Reasons:** Real provider evaluation was supplied as 20 successful calls, 19/20 correct overall, 9/10 clear direct cases, zero incorrect direct routes, 4/4 ambiguous and multi-department decisions, 2/2 unrelated cases, 1/1 critical safety case, 15,069 input tokens and approximately 0.60-second mean response. The only non-direct clear case scored 70.85%, correctly below the 0.85 direct-routing threshold. Do not lower the threshold to fit this case.
- **Benefits and trade-offs:** Removes local model memory/download requirements and BART-exclusive runtime dependencies; enables dynamic decision questions. Adds network, account/token, provider availability and possible usage cost dependencies; independent scores remain uncalibrated model outputs and require conservative local policy.
- **Privacy:** Approved to transmit only organization-visible, noncritical title/description plus department names/responsibilities. Private and reporter-marked critical reports must go to Super Admin review without external inference. No identity, location, asset identifier, evidence or attachments. Use non-sensitive demo data. Visibility cannot guarantee that a free-text description contains no sensitive detail; this limitation must remain documented.
- **Fallback:** Missing credentials, disabled AI, ineligible privacy/severity, provider failures, malformed responses, ambiguous/unsafe scores, unavailable departments or managers all preserve the saved issue and use Super Admin review. Manual routing stays available. Automatic routing remains disabled until the integrated production-adapter evaluation passes the release gate.
- **Approval:** Explicit user approval in the Phase 07 migration conversation: provider replacement and execution plan approved; privacy boundary and single-department missing-runner-up behavior explicitly approved.
- **Affected specifications:** AI-related clauses in `AGENTS.md`, README, V3.1 plan, shared contract, master index, Phase 07 and Phase 10 plans; Phase 07 tests/evaluation guidance; project state, implementation log and viva guide.

## D-005 — Frontend experience upgrade

- **Context:** The integrated Django workflows are functional, but the shared site shell, public entry, account screens and role workspaces do not present those capabilities with a coherent, discoverable visual experience. Some copy still describes completed features as future work.
- **Decision:** Upgrade the presentation layer as Phase 11 using Django templates and the existing vanilla CSS asset. Use an editorial operations-studio visual direction with clear role workspaces, meaningful status hierarchy, responsive layouts and accessible forms/navigation.
- **Boundaries:** Preserve all backend workflows, URLs, data contracts, permission checks, private visibility and AI/provider behavior. Add no framework, runtime dependency, remote asset, or unrelated product feature.
- **Rationale:** This improves the user-facing experience while retaining the course-aligned MVT architecture and keeps the frontend explainable to the student team.
- **Implementation note:** Visual review revealed the existing Worker template expected parent progress values that its view did not supply. The approved scope allows read-only display context; the view now annotates required/completed order counts without changing workflow behavior.
- **Approval:** Explicit user instruction on 2026-12-11: “just change the frontend … from landing page to signup page … each and every bit in screen … takes this software to next level.”
- **Affected specification:** `docs/FRONTEND_UPGRADE_SPEC.md`.

## D-006 — Replace rejected V1 frontend direction with owner-authorized V2 redesign

- **Context:** The owner rejected the previously implemented Phase 11 V1 visual direction and authorized a complete frontend redesign across UI-0–UI-5. The owner explicitly approved continuous execution, modern native HTML/CSS/JavaScript techniques, rendered concept comparison, browser screenshot review and real workflow verification.
- **Decision:** Treat D-005's V1 art direction as superseded. Use the V2 implementation plan and frontend governance override as the active frontend scope. Preserve Django templates and all backend behavior, permissions, data contracts, security/privacy rules and the Cloudflare Clef-flash integration. Do not add a framework, build pipeline, runtime dependency, endpoint, business rule, or unrelated backend change.
- **Design exploration:** Three concepts were rendered with synthetic sample data: editorial list, dark operations console and resolution atlas. The resolution atlas is selected as the base because it makes the report → coordinated work → verification lifecycle visible and reflows well at a narrow viewport. The production direction will refine it with distinctive signal-orange and acid-lime wayfinding accents, warm neutral surfaces, ink typography, compact operational lists and role-specific compositions.
- **Rationale:** ResolveLoop's differentiator is accountable handoff and verification; the interface should make this journey legible rather than foreground generic dashboard metrics.
- **Approval:** Explicit owner authorization in the conversation dated 2026-12-11: “I authorize the complete ResolveLoop frontend redesign” and “Continue autonomously from UI-0 through UI-5”.
- **Consequences:** No routine approval pause is required between frontend work packages. Existing backend governance and approval boundaries continue unchanged. D-005 remains historical and is not erased.
- **Affected documents:** AGENTS.md (frontend-only execution exception), docs/FRONTEND_UPGRADE_SPEC.md (marked superseded), docs/PROJECT_STATE.md, docs/IMPLEMENTATION_LOG.md and docs/VIVA_GUIDE.md.

## D-007 — Owner-authorized V3 interactive frontend

- **Approval:** User requested implementation of `ResolveLoop_Frontend_V3_Implementation_Package` from Downloads on 2026-12-13; its included scope and execution prompt authorize continuous FE-00–FE-14 presentation work.
- **Decision:** Supersede prior frontend visual direction with board, SVG resolution loops, contextual inspector, departmental explorer and scoped actual data. Use the supplied native HTML/CSS/JS/Django contract. No new runtime dependencies, endpoints, business rules, schema or external data access.
- **Implementation boundary:** Reuse full-page routes inside a same-origin inspector dialog and retain normal POST redirects; no new async write API. Minimal read-only presentation context is permitted. Existing Cloudflare/privacy/role restrictions remain authoritative.
- **Alternatives:** Reskin existing long queues; adopt framework/SPA. Selected V3 makes existing backend responsibilities visible with progressive enhancement.
- **Affected specs:** `docs/frontend_v3/` and project records. Root AGENTS remains unchanged; owner-approved scope is recorded here rather than overwriting governance.

## D-008 — Controlled execution governance v1.2

- **Context:** The owner supplied `AGENTS.md` v1.2 on 2026-12-13. It supersedes the prior V1.1 continuous-execution policy and restores explicit approval for each major phase while retaining the frontend-only continuous execution exception approved for V2 and the V3 package.
- **Decision:** Follow the v1.2 approval boundaries, environment exceptions, evidence standards, phase handovers and documentation requirements. Keep the FE-00–FE-14 authorization from D-007 intact; it applies only to the V3 frontend presentation work and does not authorize backend contract changes.
- **Approval:** Explicit owner-provided `AGENTS.md` v1.2 instructions in the 2026-12-13 conversation.
- **Affected records:** `AGENTS.md` v1.2, `docs/PROJECT_STATE.md`, `docs/IMPLEMENTATION_LOG.md` and `docs/VIVA_GUIDE.md`.
