# Phase 07 Cloudflare Clef-flash evaluation

## Integrated production-adapter run

- **Date:** 2026-12-10.
- **Model:** Cloudflare Workers AI `@cf/cloudflare/clef-flash`.
- **Input:** The preserved 20 synthetic complaint cases from `evaluate_clef.py`; no real complaint data was sent.
- **Code exercised:** `issues.ai_utils.classify_departments()` and `issues.intelligence.decide_routing()` through `scripts/evaluate_clef_integrated.py`.
- **Report:** [`docs/evaluations/clef_integrated_20261210_151149.json`](evaluations/clef_integrated_20261210_151149.json).

| Metric | Integrated result |
|---|---:|
| Successful API calls | 20/20 |
| Routing decisions matching expected outcomes | 20/20 |
| Clear cases routed directly | 10/10 |
| Incorrect direct routes | 0 |
| Multi-department cases with every expected department detected | 4/4 |
| Unrelated cases sent to Super Admin review | 2/2 |
| Critical safety case detected and sent to review | Pass |
| Total reported input tokens | 15,949 |
| Mean request latency | 0.470 seconds |
| Integrated release gate | **PASS** |

The original standalone artifact `clef_evaluation_results.json` is preserved unchanged. Its recorded run reported 20/20 successful API calls, 19/20 routing agreement, 9/10 clear cases, and zero incorrect direct routes. The integrated result is a separate run through the production adapter. Clef scores can vary between requests; the department threshold remains 0.85 and was not lowered. The desktop boot case routed directly in this integrated run after exceeding the threshold; earlier standalone evidence routed it to review at 70.85%, which was the correct conservative result for that score. Treat scores as variable advisory outputs, not calibrated certainty.

Automatic routing remains **disabled in application configuration** (`RESOLVELOOP_AUTO_ROUTE_ENABLED=False` by default). Passing the evaluation gate permits a deliberate operator opt-in; it does not silently change local settings. Private and reporter-marked critical issues remain excluded from external inference.

## Historical BART evaluation

The prior local BART full-precision and CPU int8 experiments failed their release gate. Their reports remain at `docs/phase07_bart_historical_evaluation.md` and the linked per-case JSON files. They are historical only; BART is not an active provider and its exclusive dependencies are not required by this project.
