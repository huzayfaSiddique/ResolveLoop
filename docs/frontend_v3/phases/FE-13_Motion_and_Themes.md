# FE-13 — Motion, micro-interactions, themes and optional 3D

**Outcome:** Make the whole application feel refined and responsive without reducing usability. Dependencies: stable FE-01–12 core. Do not polish broken layouts first.

## Implementation
1. Define one motion system: quick control feedback, drawer enter/exit, board card movement after confirmed status change, loop segment transitions, subtle page/content transitions and chart reveal only where appropriate. Use CSS transitions/keyframes or Web Animations API; prefer transform/opacity. Keep typical interactions 120–250ms; no arbitrary delays, permanent bouncing, autoplay or excessive motion. Respect prefers-reduced-motion and cancel animations when stale.
2. Apply meaningful micro-interactions: button pending/confirmed feedback, filter changes, successful vote score update, selected graph node, file preview, focus highlights and closure loop flourish. Error states are as polished as success; do not hide errors behind animation. No artificial skeleton/loading for already-rendered page. Skeleton dimensions match actual loading region to avoid layout shift.
3. Optional light/dark theme: use shared semantic tokens, set theme from user preference or system media query, toggle accessible button and store non-sensitive preference locally; handle blocked storage. Ensure initial theme avoids flash where practical without unsafe inline script. Verify both themes for every status, forms, loops, charts and dialogs; not just invert colors. If time tight, complete one excellent theme first and defer second rather than ship broken contrast.
4. Optional desktop enhancements: hover affordance, copy reference/deep link (only existing authorized URLs), compact/comfortable density, keyboard help. No disclosure of secrets/private content via clipboard default. Mobile use touch equivalents, no hover-only action.
5. Three.js decision: Three.js is an external JavaScript library, not necessary for this plan. No installation/import/CDN or runtime dependency without separate approval. If approved later, prototype a nonessential 3D explorer using synthetic data, lazy load only when opened, fallback to the full 2D SVG and list, test GPU/performance/reduced motion and permissions. It must convey real work-order relationships without inventing dependencies. Do not delay core release for 3D.

## Files
`static/css/motion.css`, theme token overrides, `static/js/preferences.js` and existing component scripts. No framework or build pipeline. Reuse common feedback rather than adding duplicate listeners.

## Acceptance
- Motion confirms actual server state; failed request doesn't animate false success; no perpetual animation or layout shift that obscures controls.
- Reduced motion, keyboard, mobile and slow device behavior; no console errors or unsupported feature failure.
- Both themes pass contrast and status clarity if implemented; preference persists without private data. No mandatory 3D.

**Completion:** Deliberate interaction polish with functional fallback. Optional enhancements may be deferred explicitly, never at cost of core usability.
