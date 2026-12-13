# FE-04 — Dynamic issue inspector and contextual drawers

**Outcome:** Inspect and act on a complaint while retaining the board context. Dependencies: FE-02, FE-03. Existing full-page detail remains canonical and accessible.

## Structure
Inspector top: reference, title, canonical state and current allowed action; body sections: Resolution Loop, description/location, priority, department work, authorized routing details, activity and evidence. Use tabs or progressive disclosure only if useful; don't bury required action behind several clicks. Mobile uses full-screen detail/drawer with clear back navigation, desktop uses split panel or overlay according to available width.

## Implementation
1. Reuse actual detail view/templates and extract safe shared body partial; avoid rendering a second independent workflow. Board cards are real anchors to detail URL. Enhance link click only when supported; fetch existing authorized HTML fragment or approved scoped response. If unavailable, navigate normally. Do not fetch unrestricted object data into the browser.
2. Preserve URL/history semantics: opening details supports a deep link; Back returns to board and filters without duplicate history entries. Abort stale detail requests when selecting another card; do not show previous issue while new content loads. Handle loading, empty, 403/404, offline and expired session. Close clears sensitive content from UI memory where practical.
3. Use native dialog or accessible drawer semantics (modal focus trap only when modal, Escape, restore focus, accessible title, scroll containment). Desktop nonmodal split panel should not trap keyboard. Mobile must not cover action errors or keyboard input.
4. Render actual server-provided action forms and links for eligible role/state. Assignment opens manager form, start/complete uses worker actions, route/request/review and verification use existing workflows. Submit normal POST or authorized async adapter; show required fields, CSRF, validation and confirmation. Use server-confirmed updates and preserve rejected form input. Prevent double submission. Sensitive evidence via existing checked links only.
5. Integrate FE-05–08 panels progressively. Do not expose raw classifier response/internal notes to community or unrelated departments. Always retain an Open full page link for complex forms and JS fallback.

## Files
Existing detail template and view; `components/issue_inspector.html`, shared detail partials; `static/css/inspector.css`, `static/js/inspector.js`, common dialog/request helpers. No new route unless authorized under contract.

## Acceptance
- Open A then B quickly; only B shown; Back restores board filters/scroll; direct detail URL works.
- Close/Escape/focus return, mobile keyboard and zoom work; no background trap for split view.
- Private detail/evidence inaccessible to unauthorized viewer even through manual request; 404/403 handled safely.
- Real successful action refreshes detail/board; error remains visible and form preserved; no duplicate work order on repeated action.

**Completion:** One reusable, fully functional inspector with full-page fallback and real role/state actions.
