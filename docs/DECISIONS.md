# Decisions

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
- **Result:** Both int8 and full precision BART completed all 20 cases but failed the release gate. Automatic routing remains disabled. See `docs/phase07_ai_evaluation.md` and its per-case reports.
- **Affected documents:** Phase 07 evaluation report, project state and implementation log. Product specifications and the shared contract are unchanged.
