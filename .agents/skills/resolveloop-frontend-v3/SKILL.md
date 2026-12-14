---
name: resolveloop-frontend-v3
description: Design, implement and visually verify ResolveLoop's interactive Django frontend using HTML, modern CSS and JavaScript, with a real resolution board, circular loops, inspector, collaboration explorer and backend-driven data. Use for V3 UI work and frontend recovery; not for backend redesign.
---

# ResolveLoop frontend V3

Read `docs/frontend_v3/00_MASTER_INDEX.md`, `01_UI_IMPLEMENTATION_CONTRACT.md`, `02_VISUAL_ACCEPTANCE_STANDARD.md` (all under the same directory) and the current feature plan under `phases/`. Follow current AGENTS.md and latest frontend-only governance amendment. The owner has authorized autonomous frontend work; routine design/package approvals and lecture reads are not required. Major backend changes remain outside scope.

## Non-negotiable workflow

1. Inspect actual routes, forms, role permissions, server context, templates and assets. Map real backend capabilities and broken UI. Capture baseline if available.
2. Compare two concrete design concepts using the same synthetic data; select a coherent reference. Do not reuse rejected visual direction. Build real board + multi-dept issue + loop + inspector + successful allowed action + mobile slice. Verify before copying styles across the app.
3. Use existing Django templates, HTML/CSS/JS. No DRF, React, separate SPA, new dependency or schema change without applicable approval. No BART reintroduction, no changes to Clef-flash. Follow existing named routes, CSRF, permissions and workflows. Normal forms remain fallback for unsupported async responses.
4. Build components from actual data. Parent and order states are distinct; completed work is not reporter-confirmed closure. Show reopened and pending review. Real priority and AI reason; no fake percentages, metrics, audit events or internal data exposure. Cancelled orders excluded from required progress. Never send extra AI requests just to render details.
5. Inspect actual rendered screenshots at desktop/tablet/mobile and compare against reference. Correct concrete alignment, typography, spacing, density and interaction defects. Test keyboard, contrast, reduced motion, error states, long/empty data and real role workflows. A screenshot alone does not prove functionality; a passing Django test alone does not prove visual quality.
6. Continue approved UI packages without routine pauses. Report milestones. Respect maximum three targeted repairs per unresolved defect, preserve team changes, small reviewed Git commits and authorized pushes, and security. Missing Git/browser/MCP doesn't block independent tasks, but mark verification unavailable. Ask only for material out-of-scope changes.
7. Final handover: screenshot paths, capability coverage, acceptance results, actual tests, unverified limitations, files touched, Git status, viva notes. No false completion claims.

Use the existing browser/Playwright capability and optional Figma only as needed. No external design data uploads without authorization. No third-party runtime library required for loops or explorer; use SVG and accessible text alternatives. Three.js remains optional and separately approved. Quality target: a coherent, distinctive operational product whose interface exposes the real backend, not a generic dashboard skin.
