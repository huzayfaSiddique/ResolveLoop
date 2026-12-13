# FE-06 — AI routing intelligence panel

**Outcome:** Show real Clef-flash classification and deterministic routing reasons, not a generic AI badge. Dependencies: FE-04, current AI adapter and recorded results. Preserve provider, privacy decisions, evaluation gate and threshold policy.

## Data requirements
Read actual `routing_method`, saved sanitized classifier result/reason and any recorded model/timestamp. Current approved provider is Cloudflare Clef-flash. Historical BART plan copies are superseded. Independent `noul` scores are not mutually exclusive; display as individual rows or dot plots, not a normalized pie or accuracy probability. Show only actually recorded data. No inference call on opening detail.

## Implementation
1. Add role-scoped panel for admin and explicitly authorized managers only. Community/other roles get safe status reason if permitted, never raw provider output or internal thresholds/details that are disallowed. Do not expose credentials, tokens, account ID, private data or raw API errors.
2. Design hierarchy: routing outcome and reason first, ranked actual department scores second, none/unclear and safety checks separately. Display threshold markers from current settings if authorized; do not hardcode divergent policy. Label score as model relevance signal, not guaranteed correctness. Explain actual reason code (e.g. low score, strong second candidate, critical, unavailable manager, manual privacy, failure) using current backend mapping. If reason not stored, display Not recorded; do not invent natural-language rationale.
3. Use independent horizontal dot plots or compact SVG marks with exact numeric labels and readable text. Do not animate to fictitious values. For high multi-dept scores, show admin review required, not automatic task creation. Preserve actual manual route outcome if admin overrode recommendation; label AI suggestion vs final destination separately where recorded.
4. Handle private/noncritical visibility rules as approved: private and reporter-marked critical complaints go straight to manual review without external inference. Display Not sent / manual review only if supported by stored reason. Missing scores = no inference result; not zero. Distinguish disabled AI, fallback and existing manual review. No new external data sharing for visualization.
5. Link eligible admin to existing routing action. Never rerun classifier just to reveal results. For old records with absent details, provide honest empty state. Preserve historical evaluation evidence separately from live scores.

## Files
`components/ai_routing_panel.html`, `static/css/ai-panel.css`, optional presentation-only JS; existing scoped issue detail context. Avoid changes to `ai_utils.py` or AI settings merely for visual work.

## Acceptance
- Real direct route, low confidence, multi-dept, critical, private, disabled and failure cases render honestly; missing score not shown as zero.
- Independent scores can sum above 100%; exact values and actual route reason match record.
- No unauthorized scores/raw payload in HTML, JSON, network or tooltips; no additional inference requests from panel rendering.
- Actual admin route remains operational and audited.

**Completion:** An explainable, evidence-based AI interface without changing routing or exposing protected data.
