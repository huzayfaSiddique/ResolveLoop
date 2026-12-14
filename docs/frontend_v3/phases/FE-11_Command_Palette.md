# FE-11 — Command palette and intelligent navigation

**Outcome:** Fast accessible navigation and permitted issue lookup via Ctrl+K (Cmd+K where appropriate), with a visible button alternative. Dependencies: FE-10.

## Implementation
1. Build a command registry of actual allowed named routes/actions from role-scoped server context. Include navigation (board, my reports, report issue, review/exception queue, analytics when allowed) and safe recent/filter links if supported. No hardcoded links to absent features. Commands that change state must navigate to existing form, never mutate directly.
2. Use accessible dialog with search input, result list and keyboard navigation (Up/Down/Enter/Escape), focus trapping and return. Register shortcut outside editable controls or respect browser/user shortcuts; visible search button always available. Use semantic buttons/links and announce results count. Search by reference/title/route name only within already authorized data.
3. For issue search, reuse existing scoped search route or approved read adapter. Do not preload all issues or unauthorized titles. Debounce and abort old requests. If only current-page data available, label scope and link to full server search; no misleading global results. No private query cache, no sensitive search history. Use textContent for user input.
4. Group results by Navigation / Issues and current role, cap display and support Enter on active result. Show no matches, loading, error and login expiry. Preserve current filters where relevant. Optional keyboard shortcuts for board navigation or report, discoverable in help; don't intercept normal typing.
5. On selection use existing link or inspector deep link, close dialog, restore sensible focus. Keep browser navigation and no-JS search available.

## Files
`components/command_palette.html`, `static/js/command-palette.js`, `static/css/command-palette.css`; shared dialog/request helpers and safe route registry context.

## Acceptance
- Ctrl/Cmd+K and visible button work; keyboard and screen reader navigation, focus return, mobile touch.
- Role registry matches permissions; unauthorized direct URL/issue ID rejected on server; no private titles leak in suggestions or network.
- Rapid typing stale requests ignored; empty/error state and standard search fallback.
- Choosing issue opens correct record; selecting destructive/action command does not execute mutation without existing form.

**Completion:** A professional navigation shortcut that saves real clicks and doesn't become a new data-access surface.
