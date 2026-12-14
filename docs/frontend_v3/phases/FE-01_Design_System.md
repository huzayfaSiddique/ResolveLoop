# FE-01 — Premium visual system and adaptive application shell

**Outcome:** A distinctive, coherent shell that feels like an operations product. Dependencies: FE-00. Avoid copying the rejected palette, earlier mockups or generic card dashboards.

## Build sequence
1. Create two small local design concepts for the same board + issue detail using clearly marked synthetic data. Differentiate composition, navigation, typography and density, not just colors. Render at 1440 and 390px. Select based on the visual acceptance rubric; record reference screenshot and reasoning. No design approval pause.
2. Define semantic CSS variables: background/surface/raised, primary and muted text, borders, accent and on-accent, focus, critical/warning/success/neutral, typography, spacing, radius, elevation, chart colors and motion. Choose system or properly licensed bundled fonts; no external runtime font request. Use an original/local icon family with consistent optical sizes.
3. Rework the shared `base.html` and existing partials: skip link, adaptive navigation, main landmark, role-aware links, contextual page heading/actions, messages, account/menu and breadcrumbs where useful. Use actual URLs; retain login/logout semantics. Prefer compact navigation chrome and wide workspace, without imposing a sidebar on every page.
4. Create component styles for buttons, inputs, filter chips, board cards, status labels, form sections, dialog/drawer, table/list, empty/error states and focus. Distinguish primary, secondary and destructive actions. Make consistent spacing and type scale; avoid repetitive decorative surfaces.
5. Implement responsive navigation, modal focus management and common JS initialization; no giant global script. Use CSS grid/flex and media/container queries. At small widths, navigation adapts; worker actions remain visible without hiding validation or keyboard focus.
6. Integrate one real board, card, circular loop and authorized inspector action using FE-02–04 as the reference slice. Fix rendering defects before widespread rollout. Save before/after visual evidence.

## Files (adapt to actual tree)
Existing base/navbar/sidebar/messages; `static/css/tokens.css`, `base.css`, `shell.css`, `components.css` or equivalent; `static/js/core/dialog.js`, `shell.js`; reusable template partials. Do not retain duplicate competing style systems.

## Acceptance
- Consistent tokens and alignment; readable text/contrast; no missing static assets or console errors.
- Current route highlighted correctly; unavailable role links not shown; direct URL permissions remain unchanged.
- Desktop and mobile shell work on actual pages; keyboard, Escape, focus return, reduced motion and 200% zoom checked.
- Real vertical slice passes functional and visual gate; if unavailable, explicitly report unverified.

**Completion:** Chosen reference, shared visual system and verified integrated slice before bulk redesign. Do not confuse concept screenshots with live application evidence.
