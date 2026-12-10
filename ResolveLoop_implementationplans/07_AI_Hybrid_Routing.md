# ResolveLoop — Phase 07 — AI classification and hybrid departmental routing

**Product:** ResolveLoop | **Dependency:** Phase 06 | **Goal:** classify eligible reports with Cloudflare Workers AI and apply conservative deterministic routing with manual fallback.

## Approved provider and architecture

Use Cloudflare Workers AI model `@cf/cloudflare/clef-flash` through the existing `issues/ai_utils.py` adapter and Python standard-library HTTP client. There is one supported provider. The previous `facebook/bart-large-mnli` local integration and its Transformers/PyTorch setup are superseded; historical feasibility and evaluation records remain historical evidence. No classifier dependencies are needed beyond the standard library.

Settings read `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, and `CLOUDFLARE_AI_MODEL` from the process environment; the model defaults to `@cf/cloudflare/clef-flash`. Django does not load `.env`: the operator exports it explicitly. Keep both `RESOLVELOOP_AI_ENABLED` and `RESOLVELOOP_AUTO_ROUTE_ENABLED` false by default.

## Privacy and request construction

Save the issue and creation audit event before inference. Never send private (`is_visible=False`) or reporter-marked critical issues to the provider; preserve them for Super Admin review. Only organization-visible, noncritical issue title and description may be sent, with active department names and responsibilities. Exclude identities, location, asset identifiers, photos, attachments, credentials and database contents. Use non-sensitive demonstration reports. Visibility does not guarantee that free-text contains no sensitive details; this remains a documented privacy limitation of hosted inference.

For each active database department, create an independent `noul` question with stable key `department_<id>`, department name, responsibilities, intervention instructions, and guidance for independent multi-department problems. Add `none_unclear` and `critical_safety`. Keep the evaluation's question wording strategy. POST JSON to `https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run/@cf/cloudflare/clef-flash` with model name `clef-flash`, Bearer authentication and a 10-second timeout. Do not hold a database transaction open during HTTP I/O.

Validate HTTP success, JSON shape, `success: true`, response model, exact required answer keys, `type: noul`, department mapping and finite numeric scores in [0,1]. Independent noul scores are not normalized or treated as mutually exclusive probabilities. Failures produce sanitized codes and manual review; never show provider response bodies or credentials to reporters.

## Deterministic policy

Constants: department threshold 0.85, minimum top-to-runner margin 0.20, strong second candidate 0.65, critical safety 0.50, timeout 10 seconds. Route to Super Admin review when inference fails, reporter severity is critical, safety score is at least 0.50, `none_unclear` is at least the leading department score, two departments score at least 0.65, the top score is below 0.85, the top margin is below 0.20, or the winner is inactive/managerless. Never choose an unrelated eligible department as a fallback. For one configured department, use zero as the missing second department score while still applying the unclear, safety, threshold and eligibility checks. Empty department configuration is a controlled manual-review case.

Only after these checks may workflow create one unassigned work order for the department. No worker assignment, issue closure, task decomposition, or bypass of reporter verification is allowed. Recheck department and manager eligibility inside the existing atomic workflow and prevent duplicate orders.

## Evaluation and release gate

Ordinary Django tests mock HTTP and require no credentials or inference credits. Run a separate synthetic real API smoke test and `python scripts/evaluate_clef_integrated.py`, which uses the production adapter and policy with the preserved 20 synthetic cases. Save integrated output separately from the original `clef_evaluation_results.json`. Keep automatic routing disabled until all 20 API requests succeed, at least 8/10 clear cases route directly correctly, and incorrect direct routes are zero; critical safety and boundary cases must also pass. The standalone Cloudflare evaluation is preliminary evidence, not integrated verification. Never reduce thresholds to fit the existing dataset.

Preserve the original standalone inputs and evidence: `evaluate_clef.py`, `clef_evaluation_results.json`. Preserve BART reports as superseded history. Reference the migration decision and actual integrated evidence in `docs/DECISIONS.md`, `docs/IMPLEMENTATION_LOG.md`, and `docs/phase07_clef_evaluation.md`.
