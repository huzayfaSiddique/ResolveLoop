# ResolveLoop Frontend Experience — Phase 11 V1 Specification (Superseded)

> Historical V1 direction only. The owner rejected this visual direction on 2026-12-11 and authorized a complete V2 redesign. Do not reuse the V1 art direction or treat its design constraints as current. Backend contracts and capability coverage remain applicable. V2 was implemented against the owner-provided plan, governance override, toolchain guide and frontend skill. The tracked decision, design comparison and evidence are in [`docs/frontend/design-notes.md`](frontend/design-notes.md) and D-006 in [`docs/DECISIONS.md`](DECISIONS.md).

**Status:** Approved for implementation by the user on 2026-12-11.
**Scope:** Presentation layer for the existing ResolveLoop product.
**Baseline:** Integrated `main` at `7abe2ec`; implementation branch `phase/11-frontend`.

## Objective

Make ResolveLoop's existing issue reporting and resolution workflows feel like one coherent, trustworthy product. Each page should explain its purpose, make the next action easy to find, and present backend information in a useful visual hierarchy. The experience covers the public landing and account pages, reporter/community flows, and Super Admin, Department Manager and Worker workspaces.

## Product and architecture boundaries

- Keep Django MVT, Django Template Language, HTML and the existing vanilla CSS asset. Do not add JavaScript frameworks, CSS frameworks, external fonts, remote assets, application dependencies, models, URLs or migrations.
- Preserve all workflow behavior, state transitions, permissions, private-by-default issue visibility, evidence access, CSRF protection, manual routing and AI privacy/fallback behavior. Views may supply missing read-only display context where the existing template already expects it.
- Navigation is a convenience only. Server-side role and object authorization remains authoritative.
- Do not imply that priority is an AI prediction, that analytics make predictions, or that ResolveLoop is an emergency service.
- Use only synthetic demonstration content. Do not add real complaints, people, photos or externally hosted assets.

## Experience principles

1. **Purpose before decoration:** Clear page title, short context, visible primary action, and meaningful empty/error states.
2. **One product, distinct workspaces:** A recognizable ResolveLoop identity with different task emphasis for reporting, administration, management and field work.
3. **Status tells a story:** Consistent status treatments, labels and readable progress; color never carries meaning alone.
4. **Trust through clarity:** Explain visibility, routing review, departmental work, reporter verification, and read-only monitoring at the point where they matter.
5. **Inclusive by default:** Semantic landmarks and headings, keyboard access and visible focus, labeled controls and errors, strong contrast, responsive reflow, reduced motion support, and controls usable by touch.
6. **Content is interface:** Replace obsolete “coming later” claims; use concise, action-specific labels and avoid unexplained operational language.

The approved art direction is an editorial operations studio: warm off-white canvas, deep ink text, vivid cobalt actions, restrained amber/green/red state accents, a compact monogram, strong typography scale, and purposeful grid/line motifs. Avoid generic gradient/glass effects. Core foreground/background color pairs were sampled for contrast; this is not a formal conformance audit.

## Capability-to-interface coverage

| Audience | Existing capability that the UI must make visible |
|---|---|
| Public / Reporter | Product purpose, create an account, sign in, report an issue, upload approved evidence, inspect validation errors, review possible duplicates, continue a genuinely separate report, browse/search/paginate visible issues, join/leave an issue, view own/affected reports, access protected evidence, follow departmental progress, verify completion or request explicit rework. |
| Super Admin | Organization issue summary, deterministic priority queue and filters, pending human routing, urgent safety reminder, independent AI suggestions with caveat, department workload, pending requests, read-only exceptions/analytics and work-order access. |
| Department Manager | Department-scoped priorities and workload, worker active workload, pending requests, exceptions/analytics, acknowledge and confirm severity, assign/reassign worker and deadline, and request cross-department coordination. |
| Worker | Assigned, in-progress and completed task groups; issue/work-order context; deadline and parent progress; start work; submit completion remarks and optional evidence. |
| Shared | Responsive navigation, authenticated workspace entry, clear identity/logout, Django messages, permission-denied guidance, pagination, accessible forms/tables, safe empty states and visible status. |

## Implementation sequence

1. Establish this specification, branch, and a reusable visual system in `static/css/style.css`.
2. Upgrade the shared shell: skip link, brand/navigation hierarchy, role-aware workspace shortcuts, footer, messages, and responsive layout.
3. Rebuild the public landing and About pages, then signup/login and the account dashboard.
4. Apply the shared page, panel, queue, status, metric, form, table and action patterns to all existing issue and work-order pages.
5. Review against the capability map, preserve existing functional behavior, run Django checks and regression tests, and document actual results and any unavailable browser verification.

## Acceptance criteria

- Every capability in the coverage table has an obvious, role-appropriate page or action using existing URLs.
- All app pages inherit one coherent design system; public pages explain value and invite a safe next action; operational pages foreground queues and decisions.
- No stale statement says implemented operational capabilities are still forthcoming.
- No URLs, models, workflows, authorization rules, status values, AI behavior, privacy boundaries or data contracts change.
- Forms retain Django validation and submitted values, and present labels, help, field errors and non-field errors clearly.
- Keyboard focus is visible; color is not the sole carrier of status; layout reflows at narrow widths; reduced-motion preference is respected.
- `manage.py check`, migration drift check, focused page tests and complete test suite pass. The browser review covers public/reporting and role workspaces at mobile and desktop widths when the environment permits. An unavailable live browser check is recorded as pending, not passed.
- No new runtime dependency or external asset request is introduced.

## Verification commands

```bash
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python manage.py test issues.tests.PublicPageTests accounts.tests --verbosity 1
.venv/bin/python manage.py test --verbosity 1
git diff --check
```

## Research basis

- W3C [Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/)
- W3C WAI [Form validation](https://www.w3.org/WAI/tutorials/forms/validation/) and [Notifications](https://www.w3.org/WAI/tutorials/forms/notifications/)
- GOV.UK Design System patterns for [error summaries](https://design-system.service.gov.uk/components/error-summary/), [navigation](https://design-system.service.gov.uk/patterns/navigate-a-service/), and [status tags](https://design-system.service.gov.uk/components/tag/)
- Anthropic [frontend-design skill](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md?plain=1), adapted as design guidance rather than installed as a dependency.

## Known verification limitation

Phase 10 recorded a loopback server bind denial. Representative Django in-process responses were rendered in headless Chrome using a temporary isolated SQLite database. Live HTTP interaction and screenshots for every screen/viewport remain unverified; the representative review is not presented as a full visual acceptance audit.
