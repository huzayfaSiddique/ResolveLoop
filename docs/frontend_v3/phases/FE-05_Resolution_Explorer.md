# FE-05 — Interactive departmental Resolution Explorer

**Outcome:** Visually expose the parent/child coordination architecture. Dependencies: FE-04 and actual authorized work orders. Use 2D SVG first; no invented dependencies or mandatory 3D.

## Interaction design
Central parent node shows issue reference and collaboration ring. Around it, show each permitted department/work-order node with status, meaningful label and individual ring. A parent can have multiple orders in the same department: group them visually when dense, expand group into individual orders. Connection means belongs to, not execution dependency or sequence. Selected node reveals relevant task description, deadline, assigned worker if authorized, state and next allowed action. Include pending transfer/collaboration/capacity indicators where actually present. Do not present cancelled orders as live nodes unless history view explicitly selected.

## Implementation
1. Map current authorized order queryset to safe node descriptors. Reporter/community only receives permitted progress summaries. Manager sees own dept detail plus allowed overall summary; worker own tasks; admin full graph. Do not serialize full graph then filter client-side. If no orders, show unrouted state and authorized review link.
2. Choose deterministic radial SVG arrangement for small graphs, use grouped/hierarchical layout or list for many orders. Compute positions using container size and number of nodes; avoid overlapping labels. Keep stable IDs, viewBox, layout bounds and mobile fallback. Use connectors without misleading arrow direction. Show exact counts and current status separately.
3. Implement selection using accessible HTML buttons or keyboard-operable controls paired with visual nodes. Provide list equivalent with same selection/details for keyboard, reduced motion and narrow screens. Click or keyboard opens node detail panel; full order link uses actual authorization. Pan/zoom only if useful; no mandatory drag to access content.
4. Show request lifecycle and cancellation via existing records, not inferred visual relationships. For real transfer, cancelled original moves to history and replacement appears after server confirmation; collaboration adds new node only after actual approved request. Pending request prevents parent verification; show blocker.
5. Refresh graph and rings on confirmed workflow change. Preserve selection if still authorized; remove obsolete node and show understandable message. Avoid expensive physics engine or per-frame animation. On mobile, stacked node list with expandable details is fully equivalent.

## Files
`components/resolution_explorer.html`, `order_node.html`; `static/js/explorer.js`, `static/css/explorer.css`; scoped view context if needed. Reuse FE-03 components and FE-04 action forms.

## Acceptance
- One, three, many orders, two orders same department, cancellation/replacement and no orders displayed correctly.
- Real completed child updates parent collaboration count; pending requests shown; verified closure distinct.
- Worker/manager never gets unrelated internal data; public summary safe.
- Keyboard/list alternative, mobile layout and long labels usable; no connector claims a nonexistent dependency.

**Completion:** A working explorer integrated into issue details that makes multi-department resolution understandable in seconds.
