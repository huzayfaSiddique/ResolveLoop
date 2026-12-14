# FE-09 — Asynchronous interactions and intelligent reporting

**Outcome:** Make the site feel fast and responsive while preserving ordinary Django forms and validation. Dependencies: FE-00, shared helper already used in FE-02/04/07. No DRF, new service or SPA rewrite.

## Shared request layer
1. Consolidate request helpers: same-origin fetch, CSRF from form, pending/disabled state, AbortController for superseded reads, content-type/redirect checks, consistent error UI and accessible live messages. Normal links/forms remain fallback. Use existing supported response types. Any new endpoint or response contract needs applicable approval; keep full-page flow and proceed with other frontend tasks if not approved.
2. Server confirmation precedes updates. Reconcile board, detail, ring, timeline and count from a fresh scoped response. Don't equate 200 login page with success; detect session expiry and redirect safely. No write auto-retries, no background status mutation. Read failure can retry explicitly. Avoid race conditions: last active read wins, submit once, stale response doesn't overwrite newer state.
3. Apply to supported board filters, vote, acknowledge, assignment, worker start/complete, review and verification; ordinary PRG for unsupported or complex multi-step forms. Preserve existing form field names, enctype, CSRF and action URL. No permission or state logic in JS beyond rendering.

## Reporting experience
4. Redesign actual Issue ModelForm into clear sections: what happened, where, severity and visibility, optional evidence. Keep all required fields and errors. Explain visibility vs external AI sharing per approved privacy policy; do not suggest visible equals public internet. Private/critical manual routing remains intact. Use real category/department choices as supported; don't let reporter choose routing if not allowed.
5. File input with accessible drag/drop enhancement, native chooser and previews for local images only, selected filename/type/size and remove/replace control. Existing max 5 MiB and JPG/JPEG/PNG, optional PDF rules, actual validation remains server-side. Revoke preview object URLs; no external uploads or previews of private server files without authorization. Show field errors and preserve non-file input on failed submit; explain if file must be reselected.
6. Duplicate suggestions use existing safe backend algorithm/flow. Present related visible active records with match context and authorized Join existing or Continue new actions. Do not make similarity a client rule, leak private records, silently merge, or create complaint before existing flow permits. Async preview only if supported; normal POST/confirmation is valid. Explicitly label not guaranteed duplicate.
7. Submission: show pending state only during real request; no artificial animation or progress estimation. On actual success open issue detail/board and explain manual vs routed status based on response. On classifier failure issue still saved per backend; UI reflects real fallback. Keep all input/error messages accessible.

## Files
`static/js/core/request.js`, `form-enhancements.js`, `report-form.js`; `static/css/forms.css`; existing report/duplicate/action templates; safe context/response adapter only if authorized.

## Acceptance
- JS-off report/create and workflow actions function; no duplicate issue/order on repeated click.
- Real field errors and invalid file types/size rejected by server, preserved inputs, local preview usable on mobile.
- Duplicate join/continue flows work and exclude private/unavailable records.
- Slow/offline/stale/403/login redirect cases handled, no false success; browser Back/filter state reasonable.
- No extra external AI inference or changed business rules from UI refresh.

**Completion:** Dynamic user experience using existing Django routes, with real actions and progressive enhancement, not frontend-only simulations.
