# FE-08 — Interactive activity timeline

**Outcome:** Make the issue history a readable, trustworthy narrative of actual actions. Dependencies: FE-04 and existing IssueUpdate/audit records.

## Implementation
1. Inventory actual event action values, timestamps, actor, order relation, status changes, request and decision fields. Map each supported event to a concise label/icon. Unknown event type gets neutral safe label; never fabricate events or timestamps. Order by actual timestamps and stable tie-break ID. Use real server timezone; relative time optional with accessible exact time.
2. Build vertical chronological timeline with date grouping and meaningful emphasis on key transitions: reported, routed, acknowledged, assigned, started, completed, request raised/reviewed, verified or reopened where records exist. Explicit rework grouping separates earlier attempts from current attempt. Do not infer an event solely from current status if not recorded. Show current state separately.
3. Include filters (All, routing, work, requests, verification) only for already permitted events; if server paginated, preserve correct count and show bounded history rather than pretending all events loaded. Expand long comments/remarks with keyboard-accessible disclosure. If history empty show honest state. Event details may open existing work-order link where authorized.
4. Apply current access scope before rendering or serializing. Community sees only public status events; reporter own allowed progress/evidence; manager relevant departmental events; worker assigned work; admin broader authorized history. No internal requests/notes, worker identities or raw provider payload on public timeline. Preserve protected evidence links. No edit/delete of audit records through UI.
5. After an actual successful workflow action, refresh timeline from scoped server source; don't append imaginary client event. Highlight newly confirmed event briefly, maintain scroll and focus. If refresh fails, show stale state and explicit retry for read only.

## Files
`components/activity_timeline.html`, `timeline_event.html`; `static/css/timeline.css`, optional `static/js/timeline.js`; existing detail context. No new event model or synthetic history in production.

## Acceptance
- Known audit events and timestamps match DB, reopened prior history preserved; pending and approved request shown separately where allowed.
- Empty, long and many events render; keyboard disclosure and mobile alignment.
- Unauthorized event text/identity not present in DOM/serialized data/network. Repeated GET creates no audit record.
- Successful mutation displays actual persisted event; failed mutation creates no fake event.

**Completion:** A meaningful timeline that supports accountability and viva demonstration of IssueUpdate without leaking internal notes.
