# FE-02 — Dynamic Resolution Board

**Outcome:** Make board view the primary operational workspace, with real status, priority and next actions. Dependencies: FE-00, FE-01. Reuse current scoped issue/order list views and pagination.

## Data and lane rules
Parent lanes: Needs review (`pending_review`), Ready (`open`), In progress, Verify (`awaiting_verification`), Rework (`reopened`), Closed. Use the exact canonical values from current code; do not collapse closed and completed orders. Work-order board uses pending assignment, assigned, in progress, completed; cancelled displayed as history/filter, never counted completed. Keep administrative parent board distinct from manager/worker order board. A visible community card is only a safe summary, not full operational access.

## Implementation
1. Create shared lane and card partials. Each card shows reference, concise title, status/priority, permitted department or location summary, affected count and small circular completion indicator when allowed. Use meaningful metadata, not fake worker avatars or arbitrary colors. Show critical flag with text/icon. Use real backend ordering (critical override then priority, age, tie breaker) and actual filtered counts.
2. Desktop: independent horizontally scrollable board region with clearly named columns, sticky lane headers if useful, concise cards, empty lane action hint. Use CSS Grid; do not stretch every card to equal height or make whole body scroll sideways. Mobile: lane selector or stacked status sections, comfortable tap targets and accessible list fallback. Provide list view with same filters and no duplicate unauthorized data.
3. Implement filters for status, search, priority, department (when scoped), relevant ownership and exceptions only if supported. Use URL query parameters, preserve filters across pagination, explicit reset and matching count. Debounce read requests; cancel stale ones. If endpoint cannot return fragments, use existing GET navigation instead. Never filter a single page and imply global search; label displayed vs total count. Paginate or load bounded lane batches using actual supported routes; no loading entire private database.
4. Click/tap or keyboard-select card to open FE-04 inspector; maintain deep link to full detail. Preserve selected card, focus, scroll and current filters. View/density preference may persist locally without issue data.
5. Status changes must use existing authorized forms/actions. Drag/drop may be explored only as a UI shortcut that opens the correct authorized confirmation/form (e.g. Start), not a generic write to status. No moving parent to Closed, bypassing assignment, changing department by dragging, or moving orders across incompatible lanes. If no valid workflow exists, make board read-only with explicit action buttons. After confirmed change, fetch server state and animate card movement, update lane counts and loop. Handle stale/error cases without losing card.

## Proposed files
Existing dashboard/list templates; `components/board_lane.html`, `board_card.html`, `board_filters.html`; `static/css/board.css`, `static/js/board.js`. Necessary presentation context only, no new model/status. Use shared async helper when supported.

## Acceptance
- Each canonical status appears in correct lane; reopened and pending review visible; counts match scoped server values.
- Critical/priority sort matches backend, filters and pagination survive navigation, empty lanes and long titles readable.
- Reporter/manager/worker cannot see unrelated private issue or invoke forbidden transitions via direct POST or UI.
- Successful actual transition refreshes card and count; failed/stale action leaves server state unchanged; keyboard alternative exists.
- Board works at desktop and 390/320px, with horizontal scroll confined to intended region.

**Completion:** Operational board with real data and meaningful state changes, not mock cards or a client-side shadow workflow.
