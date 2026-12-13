# Visual acceptance standard — first-class product, not a generic dashboard

## Art direction selection and reference

The previous mockups were rejected. Do not blindly reuse their palette or layout. FE-00 should select 3–5 high-quality references for specific interaction patterns, typography, information density and mobile workspaces; record URLs or local sources and what pattern is adapted. Do not copy logos, proprietary assets or an entire page. Generate two genuinely different HTML/CSS concepts with the same synthetic complex issue and compare rendered images. Use a local visual reference (or optional Figma with synthetic-only data). Select autonomously using the rubric below; the chosen screenshot becomes a reference, not a static production mockup.

Recommended distinctive motifs: segmented issue loops, a compact command header, contextual detail surfaces, connected departmental nodes and a consistent motion language. Use intentional whitespace and alignment; favor a workspace over a dashboard card collection. Choose one type scale and a restrained accent strategy; use semantic status colors independent of brand accent. Avoid oversized hero copy on every operational page, repeated decorative icons, generic gradient backgrounds, excessive glass/pills, inconsistent shadows, tiny low-contrast text and giant empty columns. Dense operational pages and calm reporter pages may differ while sharing tokens. Keep board cards concise; inspector handles detail.

## Reference quality gate

Before broad rollout, implement actual admin board + real detail inspector + loop + one successful allowed action and render at desktop and mobile. Check actual data, role scopes, missing styles, contrast and layout. Record screenshot path and at least three specific visual observations with corresponding fixes where needed. If visually broken, fix the foundation before copying it to other pages. Internal gate, not another human approval stop. If browser access genuinely unavailable, continue independent work, provide exact commands/screens to check and mark visual gate unverified; do not treat a generated concept as a verified app.

| Criterion | Weight | Evidence |
|---|---:|---|
| Task clarity and visible backend capability | 30 | Real role-specific action and information readily discoverable |
| Composition, typography, spacing and hierarchy | 25 | Rendered comparison, consistent grid and no clipping |
| Distinctive product identity | 15 | Loops/explorer integrate naturally, coherent visual style |
| Responsiveness and accessibility | 20 | Desktop/mobile/keyboard/zoom/contrast checks |
| Interaction polish and reliability | 10 | Real request feedback, errors and reduced motion |

Proposed acceptance target: at least 85/100 on the documented self-review rubric, with no serious usability/accessibility/functional/security failure. This is a review aid, not proof of external design quality. Do not inflate scores or use a numeric rating to excuse a defect.

## Rendering and accessibility

Capture 1440x900 and 1280x800 desktop, 1024x768 laptop, 768x1024 tablet, 390x844 mobile and 320px reflow. Test 200% zoom. Horizontal board scrolling is intentional inside its own region; body and unrelated layouts must not overflow. Use a mobile status selector or vertical lane alternative. No clipped controls, inaccessible small icons or sticky overlays hiding focus. Use text contrast targets 4.5:1 normal / 3:1 large and 3:1 for meaningful non-text control boundaries where applicable. Visible keyboard focus; sensible heading order; accessible dialog focus/return/Escape; live feedback; text alternatives for loops and graphs; status not color alone. Respect prefers-reduced-motion and browser zoom. Aim for 44px comfortable touch targets. Test long titles, multi-line descriptions, zero data, 1/many work orders, cancelled and reopened data, errors, missing avatars, unauthorized states.

## Performance and motion

Use local assets, compact SVGs, deferred nonessential scripts, stable layout dimensions, event delegation where useful, and avoid duplicate DOM trees for the same board unnecessarily. Measure actual browser timings where available, no invented score. Keep typical UI transitions roughly 120–250ms, use transform/opacity, don't animate every chart or block interaction. Don't use permanent spinners, artificial delays, autoplay 3D or fake load states. Update from server-confirmed state. Avoid leaking data in screenshots; use seeded synthetic accounts and authorized local development.

## Evidence matrix

For each package record route, role, viewport, screenshot path, before/after issue, actual result, unresolved limitation and regression checks. At minimum capture: admin board normal and filtered, multi-dept inspector, loop awaiting verification vs closed, AI route reason, priority change, admin exceptions, manager assign, worker mobile complete, reporter duplicate/report/verify, analytics, command palette, mobile nav, empty and error states. Screenshot alone is not proof of working interactions. See FE-14 for functional matrix.
