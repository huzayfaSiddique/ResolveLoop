# FE-07 — Dynamic priority scoring and community impact

**Outcome:** Visually explain urgency, let eligible users support a real issue, and reflect changes across board/detail. Dependencies: FE-02, FE-04 and existing priority/vote logic.

## Display contract
Use backend-calculated score, label, critical override and component breakdown. Approved formula: severity 10/25/40/50, impact min(1 + distinct non-owner voters,30), waiting min(4 x completed nonnegative days,20); total 0–100. Effective critical override sorts ahead of other issues independently of raw score. Actual affected count may exceed capped impact points. Do not implement a parallel JS scoring policy; if component values not exposed, request/use scoped presentation context computed from backend logic. Never infer current elapsed days from browser clock as authority.

## Implementation
1. Create compact priority indicator on card and detailed circular breakdown in inspector. Use distinct segments proportional to points on a 100-point scale with remaining neutral space, plus accessible legend severity/impact/waiting and max values. Display effective band and critical override separately; do not imply priority means resolution progress. Example values only in isolated prototype.
2. Render actual affected count, user membership state and eligibility. Use existing `issue_vote` form and named URL. Own report already counted once; no self-vote. Join/unjoin as supported; no voting closed or awaiting verification. Show private report rules according to actual server scope. Do not expose voter identities unless explicitly allowed.
3. Enhance submit via approved existing async mechanism or normal POST. Disable while pending, retain label and count until confirmed. On success refetch scoped current score/membership/count and lane rank; animate updated indicator, reorder only from actual server ranking. If error or stale state, show message and keep authoritative state. Never auto-retry write or add multiple votes.
4. Add filtering/sorting controls where backend supports them; show explanation for critical first and ties. Manager/admin severity adjustments use existing authorized form and required audit reason; no client-side severity editing shortcuts.
5. Display last refreshed time if scores computed on page load. No background scheduler, no time-based mutations in browser. If refresh needed, use scoped current read route with clear freshness.

## Files
`components/priority_indicator.html`, `priority_breakdown.html`, `vote_button.html`; `static/css/priority.css`, `static/js/voting.js`; reuse shared async and board refresh. Test existing priority helpers rather than rewrite them.

## Acceptance
- Exact points/caps/bands and critical override match backend for boundary cases, zero/large votes, old complaints and changed severity.
- Real join/unjoin changes count once; invalid own/closed/unauthorized vote rejected; no double-submit inflation.
- Board rank and inspector score agree after successful action; failure preserves state.
- Distinguish 100 priority from 100% completed collaboration; text alternatives and accessible legend.

**Completion:** User can see why an issue matters and see real community impact after a successful vote.
