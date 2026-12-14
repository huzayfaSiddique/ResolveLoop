# ResolveLoop — Frontend V3: interactive resolution workspace

**Tagline:** Issues In. Solutions Out.  
**Status:** Detailed frontend implementation specification, not completed software.  
**Scope:** The owner reports that the backend is complete and has authorized HTML, CSS and JavaScript frontend redesign without repeated frontend approval stops. The owner specifically selected a board view and circular progress loops. Other interaction designs below are implementation proposals within that scope. This V3 plan replaces the older frontend visual directions and extends V2; it does not replace the backend product specification, current AI configuration or security policies.

## Outcome

Build one coherent product in which users can report an issue, understand its priority and routing, see departmental responsibility, perform authorized actions, and follow the resolution until reporter verification. The differentiators must be real and visible. Avoid another interchangeable dashboard or a decorative reskin. A successful demo should show the board, segmented loops, inspector, collaboration explorer and real state changes working together.

## Start here

Read current repository AGENTS.md and the approved frontend-only governance amendment (if already applied). Read this index, `01_UI_IMPLEMENTATION_CONTRACT.md`, the relevant feature plan and `02_VISUAL_ACCEPTANCE_STANDARD.md`. Inspect actual backend and current rendered frontend. Old copies of BART-related configuration are historical; preserve the actual current Cloudflare Clef-flash implementation. Do not reintroduce BART or rewrite the backend. No coursework reading is required for UI design. Follow latest explicit owner decisions over earlier frontend plans. Use the included Codex prompt to authorize execution; never overwrite current root instructions wholesale.

## Work packages and dependencies

| Package | Plan | Depends on | Priority |
|---|---|---|---|
| FE-00 | [Audit and feature mapping](phases/FE-00_Audit.md) | Current repository | Foundation |
| FE-01 | [Visual system and application shell](phases/FE-01_Design_System.md) | FE-00 | Foundation |
| FE-02 | [Resolution Board](phases/FE-02_Resolution_Board.md) | FE-00, FE-01 | Essential |
| FE-03 | [Circular Resolution Loops](phases/FE-03_Resolution_Loops.md) | FE-01, FE-02 data | Essential |
| FE-04 | [Issue Inspector](phases/FE-04_Issue_Inspector.md) | FE-02, FE-03 | Essential |
| FE-05 | [Resolution Explorer](phases/FE-05_Resolution_Explorer.md) | FE-04 | Essential |
| FE-06 | [AI routing intelligence](phases/FE-06_AI_Intelligence.md) | FE-04 | Essential |
| FE-07 | [Priority and community impact](phases/FE-07_Priority_and_Voting.md) | FE-02, FE-04 | Essential |
| FE-08 | [Activity timeline](phases/FE-08_Activity_Timeline.md) | FE-04 | High |
| FE-09 | [Async updates and reporting](phases/FE-09_Async_and_Reporting.md) | FE-00, FE-04, FE-07 | High; shared async helpers start earlier |
| FE-10 | [Role workspaces and mobile](phases/FE-10_Role_Workspaces.md) | FE-01 through FE-09 | High |
| FE-11 | [Command palette](phases/FE-11_Command_Palette.md) | FE-10 | High |
| FE-12 | [Analytics and heatmaps](phases/FE-12_Analytics.md) | FE-10 | High |
| FE-13 | [Motion, themes and optional 3D](phases/FE-13_Motion_and_Themes.md) | Stable core | Enhancement |
| FE-14 | [Visual QA, tests and demo](phases/FE-14_Final_Verification.md) | All implemented packages | Mandatory |

## Integration order — avoid a second failed mass redesign

1. Audit rendered app and map each backend action. Verify that existing CSS/JS assets and template inheritance actually load. Fix scoped frontend foundations before layering enhancements.
2. Build an integrated vertical slice: admin board + one real multi-department issue + loop + inspector + valid action + mobile layout. Use synthetic fixtures in an isolated demo/test database, never replace existing records. Render and compare two small design alternatives with the same data. Select one and freeze the shared visual system. This is an internal quality gate, not a human approval pause.
3. Complete FE-02 through FE-09 with real data. Implement shared request/focus/error helpers as soon as required; do not delay them to FE-09 or duplicate them across features.
4. Extend the proven components across Reporter, Manager and Worker interfaces. Complete accessible search, analytics and polishing.
5. Run final regression, permission and browser tests. Report evidence and honest gaps. Optional enhancements may be deferred to protect the core.

## Execution policy

Use the existing frontend-only autonomous scope. No routine UI plan/concept/package approvals, no mandatory lecture rereads. Provide short milestone updates, a package status checklist and final handover. Keep small meaningful commits and authorized pushes if available. Preserve team changes. Maximum three targeted repair attempts per unresolved defect; do not bypass this by renaming the same failure. Distinct visual refinements are not identical failed repairs. Unavailable Git/browser/design tooling is an environment limitation: use available substitutes, report what is unverified, continue independent authorized work. Genuine functional/security failures block affected dependent features. Do not claim completion when the rendered UI or backend feature is unverified.

Proposed ordinary presentation adapters are not new business APIs: reuse existing standard Django views, named URLs and forms. Minimal read-only scoped context or HTML fragment/JSON presentation responses, and content negotiation on existing POST actions, can be proposed as necessary. Under existing governance, any new endpoint or changed API contract requires applicable authorization; if not authorized, use the existing full-page route or normal form submit. Do not stop unrelated work. Schema changes, permission changes, new runtime dependencies, new external data access, deployment, and destructive operations still require explicit approval. No DRF, React, SPA rewrite, new database model, WebSocket infrastructure or new notification system.

## Scope protection and design choices

Board is the primary workspace for operational roles; reporter intake/community board remain purpose-specific. Retain full-page URLs as accessible deep links. Circular loops are SVG; do not need Three.js. Use only real server-derived metrics. Three.js is an optional separately approved experiment, not a core implementation task. The previous images/palette were rejected: no fixed palette or copied dashboard is required. Design quality is evaluated by rendered screenshots and meaningful real workflows.

## Deliverables

Updated templates, CSS, JavaScript modules, necessary scoped presentation adapters and tests; local before/after screenshots; route-to-feature inventory; evidence of real backend transitions; responsive and accessibility checks; design decision record; final handover. Use `03_CODEX_EXECUTION_PROMPT.md` to initiate work. `04_TOOLCHAIN_AND_SKILL.md` explains development tooling. The plan assumes no access to the live local repository, so paths below are intended examples to reconcile with actual code, not proof of implementation.
