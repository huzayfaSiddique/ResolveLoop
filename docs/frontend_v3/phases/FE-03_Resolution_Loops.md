# FE-03 — Circular Resolution Loops

**Outcome:** Build ResolveLoop's signature visual language using SVG/CSS/JS, not straight progress bars. Dependencies: FE-01 and real card/detail data from FE-02.

## Three variants
- Parent issue ring: segmented categorical lifecycle — Reported, Routed, Work underway, Verify, Closed; optionally show Assigned as a real derived intermediate step, never a new parent status. Highlight current stage; explicit Needs review/Rework branches. Use stage names and real timestamps when permitted.
- Individual work order ring: Pending assignment → Assigned → In progress → Completed; cancelled is a separate historical state. Acknowledged timestamp is not a percentage. No estimated task completion percentage.
- Collaboration ring: exact completed noncancelled orders / required noncancelled orders. Show `1 of 3` and optionally 33%; no orders = Not routed. Pending requests show blocker even if fraction is 100%. Parent cannot show closed until reporter verification.

## Implementation sequence
1. Define one SVG ring component with a stable viewBox and responsive size tokens (compact 32–44px, detail 120–220px, adaptable). Use circles with `pathLength=100`, dasharray or explicit arc segments; calculate fraction from actual counts, clamp invalid display input, handle zero denominator. No additional chart library. Choose distinct segment patterns and consistent semantic colors; label status in text. Use inline SVG with escaped safe attributes and accessible title/desc IDs unique per card.
2. Map actual server states to completed/current/inactive segments in a single presentation helper. Derive assignment from order data only where allowed. Never assign arbitrary percentages like 60% in progress. Expose equivalent text (`Awaiting verification; 2 of 2 orders complete`). Screen reader access must not require hover.
3. Compact board rings prioritize count and status. Detailed ring shows meaningful lifecycle labels, current next action and branch for reopened. Large labels must not overlap on mobile; switch to legend/text when tight. Use shared token system.
4. Animate only the changed arcs after server-confirmed transitions; initialize from real server snapshot. Respect reduced motion, avoid endless spinning or animating all board cards each refresh. Add a brief closure flourish only for genuinely accepted parent closure; no confetti for unsafe cases.
5. Update all connected surfaces after a confirmed mutation: board ring, inspector ring and explorer counts. Use fresh scoped response, not client-side status guessing. With JS disabled ring renders correct initial state using DTL/CSS.

## Proposed files
`components/resolution_loop.html`, `work_order_loop.html` or one reusable variant; `static/css/loops.css`, `static/js/loops.js`; server view context if required and authorized. Prefer direct SVG in templates for first render.

## Acceptance
- Test zero, 1/1, 1/3 and cancelled orders; 100% collaboration with pending request; awaiting verification; closed; reopened and reset selected work orders only.
- No `NaN`, clipped labels or duplicate SVG IDs; correct with JS off and reduced motion.
- Progress visually changes only after accepted action; failure does not falsely close ring.
- All visible data respects viewer scope; no staff details hidden only with CSS.

**Completion:** Same ring language across board cards, detailed issue, work orders and explorer. The user can tell work completion from final resolution at a glance.
