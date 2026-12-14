# Shared frontend implementation contract

## 1. Architecture and file ownership

Use existing Django HTML templates, standard forms, named routes, static files and server-rendered context. Do not rebuild the backend or introduce a frontend framework/build pipeline. Proposed paths below are adaptable to the actual repository. Prefer existing files and extend rather than duplicate them.

```text
 templates/
   base.html
   partials/                 # existing navigation, messages, pagination
   components/               # board_card, loop, inspector, order_node, timeline, priority
   issues/                   # existing role-specific pages and forms
   accounts/ / registration/ # existing auth screens
 static/
   css/                      # tokens, base/shell, components, page styles, responsive
   js/                       # core/request.js, core/dialog.js; feature modules
   icons/                    # local original or licensed SVGs
 docs/frontend_v3/           # specifications and design/test records
```

Use normal CSS files and JS ES modules loaded with `{% static %}`. Keep one token set, one dialog/focus implementation, one request helper and one board update strategy. Avoid multiple conflicting global stylesheets. Preserve existing static filenames until all references are migrated. No runtime CDN, copied brand assets or unapproved third-party dependency. No frontend course restrictions. Real business invariants remain in existing Python workflow/access/intelligence modules.

## 2. Canonical workflow state (verify against current code)

| Parent Issue value | Board column | Parent loop meaning |
|---|---|---|
| pending_review | Needs review | Reported; routing not completed |
| open | Ready / assigned work | Routed; work has not begun, although assignments may exist |
| in_progress | In progress | Some required work started or completed; blockers may remain |
| awaiting_verification | Verify | Work is complete, awaiting original reporter confirmation |
| reopened | Rework | Resolution rejected; authorized rework decision required |
| closed | Closed | Reporter accepted; loop genuinely closed |

Work order values: `pending_assignment`, `assigned`, `in_progress`, `completed`, `cancelled`. Show cancellation as historical, not completed. Acknowledgement is a timestamp/attribute, not a new status. Pending requests and critical severity are flags, not fabricated statuses. All status names and transitions must be verified against actual deployed code. UI grouping may vary by role, but labels, counts and actions must retain canonical meaning. Keep reopened visible. No fake `resolved` database status. Do not infer parent state from UI calculations; server is authoritative.

Required orders = noncancelled orders. Completed fraction = completed required / required count, with zero orders displayed as Not routed rather than 0/0 or 100%. Pending requests prevent verification even when fraction is 100%. Closed cannot be reopened by client action. All work complete does not mean parent closed. A stage ring is categorical, not an estimated time-to-resolution or artificial percentage. If using assignment as an intermediate display stage, derive from actual order data and label mixed assignment states; do not call it a parent status. Reopened displays an explicit branch; don't pretend previous events never occurred.

## 3. Scope and access matrix

| Surface | Reporter/community | Worker | Manager | Super Admin |
|---|---|---|---|---|
| Board | Visible community summary; own reports including private | Own assigned operational orders plus ordinary member scope | Own department orders plus ordinary member scope | All issues, requests and orders |
| Inspector | Safe summary; own-report details/actions | Assigned work and authorized parent context | Department work and relevant parent context | All authorized details |
| Explorer | Own-report allowed progress only; community safe summary | Own order / permitted summary | Own department / permitted parent summary | Full work-order graph |
| AI scores | Safe route reason only if allowed, no raw payload | No raw scores by default | Only explicitly authorized scoped scores | Authorized sanitized scores/reason |
| Priority/vote | Existing eligible issue rules | Same reporter rights | Same reporter rights + authorized severity | Authorized severity/routing |
| Timeline/evidence | Public or own allowed events/files | Relevant assigned order | Relevant department | Authorized all |
| Analytics | No operational org analytics | Own workload only | Own department | Organization scope |

Follow actual access.py/permission rules and latest contract. Default deny for missing role, unknown permission or inconsistent data. Community visibility does not grant internal access. Never serialize unauthorized data then hide with CSS. No hidden private fields in DOM, JSON, search indexes, chart tooltips, localStorage, network responses or screenshot evidence. Render protected evidence using existing checked URLs. No direct public media links. Only actual reporter can verify/reject eligible issue. Manager cannot choose another department's worker; worker cannot assign or change parent status. No board drag/drop that bypasses workflow forms.

## 4. Presentation data contract (logical, not a new API)

Inspect existing context and map these logical fields to actual names. Provide only fields allowed for the requesting role. Do not change DB schema to satisfy display needs.

- Issue card: reference, title, canonical status and display label, permitted location/department summary, effective priority label + raw score + critical flag, affected count, required/completed counts where allowed, server-derived allowed action links and detail URL.
- Detail: authorized description, timestamps, issue state, existing form actions, safe order summaries, current pending blockers, verification eligibility, safe audit events and evidence URL. For missing fields show Not available, not zero or mock values.
- Work order: ID/reference, task description, department, permitted worker identity, status, current-attempt timestamps, deadline, allowed actions, resolution evidence if permitted.
- AI: actual routing method, model if recorded, sanitized independent scores, none/unclear and safety if recorded, reason and status. No credentials, raw provider data or invented explanation.
- Priority: backend-provided score/label/override and available server-derived components, actual affected count, vote eligibility and current membership. Keep actual count separate from capped impact points.
- Analytics: scoped aggregates, denominators, time period, as-of timestamp, counts and missing-data meaning. Do not send unauthorized raw rows for a chart.

Prefer DTL and `json_script` for authorized structured data. Use named URLs and normal links/forms, never hardcode routes based solely on these examples. Display timestamps in configured local zone, include accessible exact times. Avoid untrusted `innerHTML`; use `textContent`/DOM construction or server-rendered escaped fragments. Never embed issue text directly in JS strings.

## 5. Shared async and action protocol

Progressive enhancement: links and POST forms remain usable with JavaScript disabled. For already supported async responses, use same-origin fetch, cookies, CSRF token from existing form, method and encoding compatible with Django forms (FormData for files). Include Accept only if server supports it. Never disable CSRF, never mutate on GET. Prefer updating an authorized server-rendered fragment or refetching the relevant scoped page after success. If response is an HTML redirect/login/error, handle it accurately; HTTP 200 after a redirect is not proof of a successful mutation. Do not add APIs silently. Keep normal navigation for unsupported actions until an adapter is approved.

A shared helper should handle pending state, cancellation of stale reads with AbortController, response parsing and failure messaging. Prevent duplicate submissions in UI; server still enforces idempotency/state guards. Do not show committed success until server confirms; no simulated optimistic mutations. Handle validation errors, 401/403/404, stale state/conflict, offline, timeout, unexpected response, expired login. Preserve form contents and focus. Do not retry state-changing requests automatically. Re-fetch authoritative state before trying again. Restore disabled controls. Use accessible live regions for short confirmations and errors. Maintain URL query filters, browser history, focus and scroll as appropriate.

All client state is presentation only. Store non-sensitive theme/view/density preferences in localStorage with graceful fallback. Never cache private data or authentication. No automatic cross-user real-time claims: if manual refresh or optional bounded polling of existing authorized read routes is implemented, show last refreshed time, stop when hidden/closed and preserve scope. No polling of AI or repeat inference merely to show scores.

## 6. Definition of implementation status

### Manual routing severity review (D-008)

The Reporter supplies an initial severity. During manual routing, the Super Admin selects and confirms the reviewed severity and may correct the Reporter’s value. A reason is required for a correction and is retained in internal audit history. The application recalculates priority from the reviewed severity, community impact and age; it does not automatically calculate severity. Do not expose the audit reason in the Reporter-facing timeline.

Pending / In progress / Implemented / Verified / Blocked. A visual component is not Verified until actual rendering and required interactions are checked. An unavailable browser check is unverified, not a pass. Use existing AGENTS.md risk boundaries, three targeted repair attempts, scoped commits and environment exceptions. No backend modification outside authorized scope. Record necessary presentation adapter diffs, any approved exceptions, and limitations in final handover.
