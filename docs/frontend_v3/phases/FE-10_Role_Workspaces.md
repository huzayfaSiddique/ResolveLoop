# FE-10 — Role-specific dashboards and mobile experience

**Outcome:** Different roles have distinct workspaces designed for their jobs, unified by visual system. Dependencies: FE-01–09. Preserve all four roles and actual access rules.

## Admin workspace
Board as primary overview, review queue and attention list with actionable exception reasons and existing route/review/rework links. Surface AI recommendation only when authorized; priority and multi-dept count visible. Use existing organization totals with clear distinction between parent issues and orders. No fake KPIs/trends. Provide list/detail alternatives for dense queues; exception center as actual scoped view or section.

## Manager workspace
Own-department work-order board with pending acknowledgement/assignment, assigned, started and completed; filter by worker/status/priority where backend supports. Worker availability and active workload from actual records. Show required parent progress summary and permitted request status; manual assignment/reassignment, deadline and severity only using authorized forms. No automated worker suggestions. Make delayed tasks actionable, not just red counters.

## Worker workspace
Mobile-first assigned work list grouped by actionable state and priority/deadline. Large task title, permitted location, individual work-order loop, task instruction and clear Start/Complete buttons. Completion remarks required, photo optional, use existing form. Show unavailable or completed action state honestly; no parent closure. Preserve evidence scope. Test touch, camera/file input, long text, slow network and mobile keyboard. Provide bottom navigation only if useful and doesn't obscure forms.

## Reporter workspace
Primary report action, community board with safe summary and join/unjoin, My Reports incl. private, affected list, duplicate suggestions and personal resolution journey. Show verification only for eligible original reporter; reject requires reason and rework explanation. Clearly distinguish public community summary from own confidential issue. Reporter can navigate actual issue details even if not using operational board. Auth pages and home/about use same visual identity and purposeful copy, without fake product claims.

## Implementation and coverage
Inventory actual routes from FE-00. Reuse component templates and shell; don't force identical dashboard layout. Build role-specific empty state and next action. Ensure manager/admin with ordinary reporter privileges can access own reports as allowed. Test direct URLs, correct nav item, invalid profile, no assigned work, inactive department and no data. Check no generic Django default templates remain in user-facing paths; Django admin configuration UI may retain its native interface unless separately scoped. Preserve logout POST and login next behavior.

## Files
Existing dashboard templates, community/my/affected lists, workorder/detail/action templates, account/login/register/home/about and error pages, shared CSS/JS. Use real named routes and context. No role/permission changes.

## Acceptance
- Four synthetic role sessions; each sees actionable relevant data, no cross-department/private leaks.
- Real reporter → admin → manager → worker → reporter journey with board/loop updates; manager can request transfer/collab; admin review and rework available.
- Mobile worker completes valid task without layout obstruction; reporter verifies only after eligible state.
- All mapped real routes accessible, with sensible empty and error states; desktop/tablet/mobile visual evidence.

**Completion:** The product showcases the actual backend across all four roles rather than only a polished admin homepage.
