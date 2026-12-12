# Frontend V2 design record

**Owner authorization:** 2026-12-11, continuous execution through UI-0–UI-5.
**Code baseline:** `phase/11-frontend`; pre-existing `.gitignore` change is user-owned and preserved.
**Scope:** Presentation only. Existing Django routes, models, permissions, privacy boundaries, workflows and Clef-flash behavior remain authoritative.

## UI-0 inventory and baseline

The live route map is defined in `config/urls.py`, `accounts/urls.py` and `issues/urls.py`. Screens cover public home/about; signup/login; Reporter workspace, report creation/edit, duplicate review, community search/list, own/joined reports, issue detail, evidence and verification/rework; Super Admin operations, routing, department request review and monitoring; Department Manager queue/order actions/analytics; Worker task groups/order details/start/completion; and not-found/permission-denied/error states. Existing forms and their POST/CSRF/PRG contracts are in the current Django templates and views.

Current review surfaces had consistent color and spacing but made the public site feel like a familiar template, used an orbit illustration disconnected from live report content, repeated the same hero/card framing on distinct roles, and gave the operations queue less visual distinction than decorative sections. The mobile Reporter view retained the same general pattern instead of making the next action and issue status the first read. Baseline screenshots were taken from the actual Django app using an isolated temporary SQLite DB populated only by `seed_demo` synthetic data:

- `evidence/before-landing-desktop.png`
- `evidence/before-landing-mobile.png`
- `evidence/before-login-desktop.png`

The baseline's browser-generated `/favicon.ico` request was replaced by an explicit, local SVG favicon during UI-1. The final live homepage loaded with no console warnings or errors.

## Reference study

Patterns studied, adapted rather than copied:

- [Linear UI refresh](https://linear.app/changelog/2026-03-12-ui-refresh): consistent navigation and focused scanning. ResolveLoop adaptation: a stable shell with real role-specific navigation and concise queue rows.
- [Linear issue creation](https://linear.app/docs/creating-issues): contextual intake and keeping creation friction low. Adaptation: clear form grouping, privacy explanation and the existing duplicate review path.
- [GOV.UK Design System task list](https://design-system.service.gov.uk/components/task-list/): visible progress and clear labels. Adaptation: a lifecycle rail using real Issue/WorkOrder states, with text labels and a plain-list fallback.
- [Basecamp 5](https://basecamp.com/5): a product surface that organizes collaboration around work. Adaptation: emphasize the handoff and the person’s next action rather than adding generic analytics.
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/): contrast, keyboard, target sizing and reflow checks inform implementation and browser review.

## Rendered concept comparison

All concepts were coded as isolated HTML prototypes with clearly synthetic data, served locally and captured in Playwright at a 780 CSS-pixel viewport. The selected concept also has a 390 CSS-pixel capture. Scores are design judgments on a five-point scale, weighted by the approved V2 rubric.

| Concept | Distinctiveness 25% | Task clarity 25% | Type/hierarchy 20% | Access/responsive 20% | Coherence 10% | Weighted |
|---|---:|---:|---:|---:|---:|---:|
| Editorial workspace | 3.0 | 4.0 | 4.0 | 3.5 | 4.0 | 3.7 |
| Precision control room | 3.5 | 4.0 | 4.0 | 2.5 | 3.5 | 3.5 |
| Resolution atlas | 5.0 | 4.5 | 4.5 | 4.5 | 4.5 | 4.6 |

Rendered evidence:

- `evidence/concept-01-editorial.png`
- `evidence/concept-02-control-room.png`
- `evidence/concept-03-resolution-atlas.png`
- `evidence/concept-03-resolution-atlas-mobile.png`

The editorial direction is legible and calm but could fit many unrelated products. The control-room direction has clear operational density but its mobile rows became cramped, and the dark rail consumed too much of the small viewport. The resolution atlas ties its visual language to the product’s defining lifecycle; at mobile width its navigation, queue, progress rail and next-action panel reflow without horizontal overflow. Its prototype’s display copy and status labels are synthetic and will not be carried into production as metrics or user data.

## UI-1–UI-5 rendered review and refinements

Final production screenshots were taken from the live Django app, rendered against the isolated synthetic database described above, and visually inspected. The primary landing page was reviewed at 1440×900, 1024×768, 768×1024, 390×844 and 320×900. Auth, Reporter, community, issue detail, routing, Super Admin, Manager, Worker, analytics and verification screens were also captured. The final V2 evidence names begin `ui2-`, `ui3-`, `ui4-` or `ui5-`; the rejected V1 baseline and three concept images remain separately labeled.

Visual critique led to these changes before approval-ready screenshots:

- Removed the ring backdrop when it visually echoed the rejected V1 motif; the drawn line and three labeled stages now carry the lifecycle illustration.
- At 768px, absolute stage labels collided in the narrow split hero. The hero now stacks below 850px, giving the path full width. At widths up to 430px, the path becomes a text-first ordered list so the reporter-check label and caption cannot collide.
- The manual routing view originally exposed ten empty work-order forms at once. JavaScript now hides only unused pre-rendered rows and reveals the next row with a focus transfer and live status announcement. All rows are still visible without JavaScript, and the existing formset size/POST contract is unchanged.
- Verification radio inputs were visually separated from their text by the default widget markup. The template now renders labeled choice cards around the original bound fields; backend values and names are unchanged.
- Analytics no longer shows a self-link back to Analytics. The 403 view now explains the blocked access and provides legitimate destinations.
- Post-handover review found the oversized serif About heading visually disconnected from the rest of the interface and awkwardly wrapped. It now uses the shared sans-serif family at a smaller responsive scale; desktop and 390px captures are `ui6-about-desktop.png` and `ui6-about-mobile.png`.

Browser checks at 320px reported no horizontal overflow for landing, About, login, signup, community list, routing, issue detail, analytics and operations. A 720px viewport was also used as a practical layout check for 200% zoom reflow. The mobile menu opened via its button; Escape closed it and returned keyboard focus to that button. Full dashboard widths at 390px reflow to one column. A complete synthetic route/assignment/completion/verification flow ran in Playwright through the same Django views and POST forms.

Current final screenshots include `ui5-home-desktop.png`, `ui5-home-1024.png`, `ui5-home-768.png`, `ui5-home-mobile.png`, `ui5-home-320.png`, `ui5-login-desktop.png`, `ui5-login-mobile.png`, `ui5-signup-desktop.png`, `ui5-signup-mobile.png`, `ui2-report-form.png`, `ui2-issue-detail-desktop.png`, `ui2-verification-form.png`, `ui3-admin-desktop.png`, `ui3-admin-mobile.png`, `ui3-manager-desktop.png`, `ui3-manager-mobile.png`, `ui3-worker-desktop.png`, `ui3-worker-mobile.png`, `ui3-routing-review.png`, `ui5-routing-mobile.png`, `ui4-analytics-desktop.png`, `ui5-forbidden-page.png`, `ui6-about-desktop.png` and `ui6-about-mobile.png`. All report/example text visible in these images is synthetic seed content.

## Backend-to-screen follow-up audit — 2026-12-11

Reviewing the rendered Issue and WorkOrder pages against their actual model fields found that the interface showed current status but hid useful workflow evidence: reporter detail did not identify the owning departments or show completion remarks, and the WorkOrder page did not surface its recorded routing, acknowledgement, assignment, start and completion times. The Issue page now lists each visible required order with its department, state, completion remarks and protected evidence link. The WorkOrder page now presents the recorded milestone timestamps and links back to the parent issue. The parent reporter-check stage uses the actual verification/closure timestamps. Department task text and request comments remain on their scoped staff surfaces.

The follow-up was checked with `manage.py check`, targeted template compilation and `git diff --check`. Updated Issue and WorkOrder pages were rendered with isolated synthetic seed data at desktop and 390px widths; both reported no horizontal overflow at 320px. The temporary screenshots live in the active Codex workspace scratch directory, while the committed evidence set remains the original UI-0–UI-6 review.

## Owner-directed experience follow-up — 2026-12-11

The owner asked to apply the original whole-site direction to the live project, including a distinct ResolveLoop logo, understandable forms, and interactive work progress. The shared shell now uses a three-node loop mark. Report intake is grouped into four sections and advances only after the current required fields are valid; its backend form names and submission remain unchanged, and all fields remain visible without JavaScript. Worker queue cards and the order detail now render the assigned → in progress → completed sequence from the actual WorkOrder status, using both a circular meter and labeled stages. The completed worker state and report intake transition were reviewed with synthetic data on the live Django templates; no backend or provider behavior changed.

## Selected art direction

Use the resolution-atlas concept as the foundation, with a purpose-built system rather than a direct mockup conversion:

- Warm mineral canvas, graphite/forest-black text, signal-orange actions and identifiers, and a small acid-lime marker for active progression. Status colors stay semantic and are paired with explicit labels.
- A distinct “loop line” motif: small indexed stages and connected work-order progress, derived only from authorized actual state/history. Avoid the V1 orbit artwork, navy/teal combination, glass/gradient effects and repeated dashboard hero cards.
- A system sans keeps editorial headings, account pages and operational data cohesive; no external font request.
- Dense issue and work queues use structured rows, not one large card per item. Reporter, Super Admin, Manager and Worker views get different task compositions while sharing tokens, status language and navigation.
- Motion is brief and positional, with `prefers-reduced-motion` support. Native JS enhances existing routes and form feedback only; Django remains the authority.
- Public copy explains the workflow without claims of automated resolution. No fake KPIs, testimonials, notifications, charts, or placeholder actions.

## Execution plan and acceptance checks

1. UI-1: apply the frontend-only AGENTS exception; build tokens, shared shell, responsive navigation, landing/About and auth pages; fix favicon request; validate real public/auth routes.
2. UI-2: rebuild Reporter/community/reporting/detail/verification flows; keep validation, upload, duplicate, visibility and protected evidence contracts; test real reporter journey.
3. UI-3: redesign Super Admin, Manager and Worker operations; retain actual scoped queues and POST actions; verify authorized workflow end-to-end and Worker mobile layout.
4. UI-4: present actual priority, exceptions and analytics with transparent labels; add only useful native interactions and accessible data alternatives.
5. UI-5: inspect real screenshots at 1440×900, 1024×768, 768×1024, 390×844 and 320px reflow; test zoom, focus, reduced motion, errors/empty/long text, browser console/network, real roles and regression suite; update docs and handover.

Acceptance: no backend schema/API/permission/workflow/provider change; no new runtime dependency; all existing role routes and actions remain available; visible status never depends on color alone; all layouts reflow at 320 CSS px and target viewports; frontend interactions work with keyboard and reduced motion; actual screenshots and tests are stored/reported truthfully.
