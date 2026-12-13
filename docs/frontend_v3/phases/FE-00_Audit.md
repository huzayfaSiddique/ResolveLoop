# FE-00 — Recovery audit and backend capability mapping

**Outcome:** Establish what is actually working, where the visual failures originate, and how every backend capability will be represented. Do not write another speculative design before this inventory. Dependencies: current repository, real routes, existing synthetic test accounts if available.

## Implementation sequence
1. Inspect AGENTS.md, current decisions, route names, views, forms, access helpers, workflow functions and real static/template tree. Record existing Django/JS/CSS dependencies, CSS order, missing assets, template inheritance errors and mismatched context names. Do not reread all lectures or modify business logic.
2. Run existing checks/tests and use available browser tool on actual local server. Capture current screenshots for reporter, manager, worker and admin. Inspect network/console errors, computed layout, broken links, mobile overflow and inaccessible controls. If browser unavailable, use Django client and source checks, explicitly mark visuals unverified.
3. Build `docs/frontend_v3/capability-matrix.md`: feature, actual route/view, role, data, allowed action, current UI, missing/broken items, proposed package, test case. Cover create/edit/delete eligibility, visibility, duplicates, voting, AI/manual route, acknowledgement, assignment, start/complete, requests, rework, evidence, verification, exceptions and analytics. Record absent backend capabilities, don't invent them.
4. Use synthetic test data in an isolated approved environment: one unrouted issue; one visible single-department issue; one private report; multi-dept with completed and active orders; all orders complete but pending request; awaiting verification; reopened; closed; overdue order. Reuse existing demo seed if safe. Never flush the real database.
5. Identify the first vertical slice: authorized admin board, a multi-department issue, inspector and actual action. Gather design references and document why each pattern supports the task. Choose two small concept directions (not earlier rejected mockups). Proceed into FE-01 without a routine approval pause.

## Expected files
`capability-matrix.md`, `design-notes.md`, baseline screenshots in a local ignored evidence directory, existing tests as needed. No schema changes. Inventory real paths before creating new modules.

## Acceptance tests
- All implemented core backend actions are mapped to a real reachable screen or documented gap.
- Actual role permissions identified; private evidence and internal events are never inferred from public visibility.
- Existing frontend defects have reproducible examples; baseline results include actual commands and observed failures.
- The agent knows which routes and templates already support partial updates; unsupported async behavior is not assumed.

**Completion:** Prioritized recovery list, real data/route inventory and vertical-slice definition. Existing functional/security failures block dependent tasks only; keep unaffected work moving. Report environmental limitations without declaring UI verified.
