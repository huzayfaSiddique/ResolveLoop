# V3 design and acceptance record

Owner requested implementation of the supplied V3 package on 2026-12-13. Existing frontend-only autonomous scope applies; backend/API/provider/security boundaries preserved. Source baseline b828809, current branch phase/12-frontend-v3.

## Concepts

Rendered `concepts/dispatch.html` and `concepts/control.html` at 1440 and 390px. Screenshots in `/tmp/resolveloop-v3-evidence/concept-*.png` are synthetic prototypes, not application evidence. Initial capture exposed missing UTF-8 declaration; added it and recaptured.

Dispatch uses a horizontal top bar, cool light canvas and horizontally aligned status lanes. Control uses a graphite rail, two-column board and persistent inspector. Dispatch is selected: lanes read in lifecycle order without competing rail; mobile can use vertical lanes; lighter surface makes form errors and task data easier to scan. Control's rail and fixed inspector reduce useful board width and make hierarchy less immediate. The selected reference is `concept-dispatch-1440.png` with mobile companion. Final composition must improve the prototype's sparse header and weak distinction between task completion and parent lifecycle.

No visual score is treated as completion evidence. Actual slice gate must pass before rollout. Reference sources already studied in V2: Linear issue creation/navigation, GOV.UK task-list labels and WCAG reflow/keyboard guidance; V3 adapts those interaction patterns, not their brand assets.

## Package tracker

FE-00: Implemented; audit, route inventory and baseline are recorded. FE-01/02: Shared responsive board styles and role-specific Admin/Manager/Worker real-data lanes implemented; visual gate passed at desktop/mobile after fixing the lifecycle legend overlap. FE-03/04: Categorical parent/order loops and same-origin issue inspector implemented; Escape closed the inspector and restored focus. FE-05: Scoped department explorer implemented as a connected accessible list and rendered on issue detail. FE-06: Saved score/reason panel is Super Admin only; no inference on GET; authorization is test-covered. FE-07: Backend priority breakdown and existing vote form retained; automated coverage passes. FE-08: Role-scoped, comment-free timeline implemented and rendered during the synthetic lifecycle. FE-09: Existing PRG forms remain canonical; manager acknowledge/assign, worker start/complete and reporter verification were exercised through UI. FE-10: Role workspaces use shared board components while retaining allowed actions and queues; all three role boards passed responsive review at 1440/390/320px. FE-11: Current-page/role-navigation command palette implemented; Ctrl+K, filtering and ArrowDown/Enter selection passed. FE-12: Status distribution chart uses scoped actual database counts; Admin analytics rendered at 1440/390px; optional heatmap omitted because there is no approved date-bucket metric. FE-13: Existing reduced-motion rule verified by emulation; optional animation/theme enhancements deferred. FE-14: Partial browser matrix complete; remaining cases below. No claim of whole-matrix completion.

## 2026-12-13 implementation checkpoint

The board now spans Admin parent issues, Manager department orders and Worker assigned work. Issue details add state rings, exact collaboration counts, a role-scoped work-order explorer, an admin-only panel for saved sanitized Clef-flash scores, a server-calculated priority breakdown, and a bounded comment-free timeline. Analytics use real scoped state counts; the authenticated command palette searches only role navigation and currently rendered authorized links. Existing forms and named routes remain the mutation path. The full 141-test suite passes. The live review server succeeded later using a temporary isolated database, superseding the initial bind error recorded earlier; the resulting screenshots below are actual application evidence, not concept references.

The same-origin detail header remains scoped to the existing authorized issue detail view. The synthetic review database `/tmp/resolveloop-review-v3.sqlite3` is isolated from the project database. Visual review found that the six-stage legend shared the loop's circular grid and overlapped the ring; `templates/components/resolution_loop.html` now places the legend beside the ring, with scoped CSS in `static/css/style.css`. The revised issue detail was inspected at desktop and narrow widths.

### Browser evidence matrix — 2026-12-13

| Surface | Route / role | Viewports reviewed | Result and screenshot prefix |
|---|---|---|---|
| Operations board | `/management/` · Super Admin | 1440×900, 1280×800, 1024×768, 768×1024, 390×844, 320×760 | Six parent-state lanes use an intentional horizontal board scroll on desktop and vertical lanes on narrow screens; document width matched each viewport. `v3-admin-*` |
| Department board | `/department/` · Manager | 1440, 390, 320 | Department-only order lanes and exception center render; no document overflow. `v3-manager-*` |
| Assigned work board | `/worker/` · Worker | 1440, 390, 320 | Only assigned work appears; no document overflow. `v3-worker-*` |
| Issue detail / loops | `/issues/1/` · Super Admin; closed `/issues/2/` · Reporter | 1440, 390, 320 | Status ring, legend, priority, 1/2 collaboration and connected order list render; legend overlap fixed. Closed-state evidence: `v3-issue-closed-1440x900.png`; in-progress views: `v3-issue-*` |
| Inspector | `/management/` · Super Admin | 1440 | Opens same-origin scoped detail; Escape closes and focus returns to the originating issue link. `v3-inspector-1440.png` |
| Command palette | `/management/` · Super Admin | 1440 | Ctrl+K opens; an issue query narrows results and ArrowDown/Enter navigates. `v3-command-palette-1440.png` |
| Role-scoped palette | `/worker/` · Worker | 1440 | An unrelated report title returned no results; the assigned task title returned exactly one current-page link. Escape closed the palette. |
| Board filter | `/management/` · Super Admin | 1440 | Status=Open returned exactly one issue (RL-0004); other lanes displayed their empty states. |
| Analytics | `/analytics/` · Super Admin | 1440, 390 | Real scoped counts and readable status bars; no document overflow. `v3-analytics-*` |
| Work order | `/work-orders/3/` · Manager/Worker | Mobile 390 in manager action view | Acknowledge/assign and start/complete paths showed server-confirmed status messages; see workflow evidence below. `v3-manager-assigned-task-390.png` |
| Report and community | `/issues/new/`, `/issues/3/` · Reporter/Voter | 390 | Whitespace-only title was rejected; valid report saved as RL-0003. Duplicate review offered join or continue; join raised affected count to 2, unvote returned it to 1, and voting again returned it to 2. `v3-community-vote-390.png` |
| Vote POST guards | `/issues/5/vote/`, `/issues/3/vote/` · Voter/Reporter | 390, 1440 | Two identical `join` POSTs by a non-owner yielded one membership and one `vote_joined` event. A Reporter’s direct `join` POST on their own public report returned 403, with no owner vote or vote event. The 403 was an expected authorization response. |
| Protected evidence | `/issues/new/`, `/evidence/issue_photo/6/` · Reporter/Voter | 1440 | A generated 12×12 PNG was selected and saved with RL-0006; the Reporter opened it through the protected evidence view, and an unrelated voter received 404 for that URL. |
| Upload validation | `/issues/new/` · Reporter | 1440 | A valid PDF was saved with RL-0007. Non-image photo and non-PDF attachment attempts were rejected with field errors; a valid 6.75 MB PNG was rejected with the 5 MiB limit message. Invalid attempts did not create issues. |
| Reporter rework | `/work-orders/6/`, `/issues/6/verify/`, `/issues/6/rework/` · Manager/Worker/Reporter/Super Admin | 1440 | Manager acknowledged and assigned Facilities work; Worker started and completed it; Reporter requested rework; Super Admin planned another attempt. The parent returned to Open with the required order pending and the timeline retained the previous completion and decision. Full-page capture: `v3-rework-planned-1440-fullpage.png` (1440×2873). |
| Multi-department route | `/issues/4/route/` · Super Admin | 1440×900 | Existing route form created required Electrical and Facilities orders (RL-0004, WO-0004/0005); detail displayed 0/2 complete. `v3-two-department-1440x900.png` |
| Privacy and critical review | `/issues/4/`, `/issues/5/` · Voter/Reporter | 390 | Unrelated voter received 404 for private RL-0004. Public Critical RL-0005 remained Pending review; isolated settings had AI and auto-route disabled, with no provider call. `v3-critical-review-390.png` |

Screenshots are stored locally at `/tmp/resolveloop-v3-evidence/browser-review/`. All listed scroll-width checks equaled the viewport width. Normal rendered pages reported zero console errors or warnings. Deliberate private-detail/evidence 404s and the owner vote POST 403 produced expected HTTP-error console entries (the 404 page also requested a missing favicon). Reduced-motion emulation matched the existing rule (`1e-05s` transition and animation durations). Command palette Ctrl+K, search filtering and ArrowDown/Enter navigation opened an authorized issue.

### Synthetic workflow evidence and remaining FE-14 cases

In the temporary database, a Manager acknowledged a Facilities task, confirmed severity and assigned an eligible Facilities worker with a deadline. The Worker started and completed it with required remarks. Its Reporter saw 1/1 orders complete, accepted the resolution, and the parent moved to `Closed`; the timeline advanced to five events. This confirms a representative existing workflow through the updated screens; it is not a claim that every FE-14 journey is complete.

Remaining browser matrix: transfer/collaboration request and decision paths; unauthorized direct POST attempts on other role-scoped actions; empty/long layouts; disabled JavaScript and failed/offline requests; actual 200% browser zoom; logout, history, session expiry and broader keyboard/mobile navigation. Existing automated tests cover applicable backend permissions/workflows. FE-14 remains partial. FE-13 optional dark theme and additional motion are deferred; no 3D/dependency was added.

## Evidence policy

Screenshots remain local under `/tmp/resolveloop-v3-evidence`; only synthetic review data is used. Optional heatmap, dark theme and 3D can be deferred per V3 plan; FE-14 remains in progress until its outstanding matrix is recorded and reviewed.

## Final FE-00–FE-14 gap audit — 2026-12-13

The owner requested a complete requirement-by-requirement review against all fifteen packages, the shared contract and visual standard. The implementation was inspected before editing. No model, migration, URL, dependency, AI, workflow rule, or permission contract changed. The audit found two implementation defects and fixed both: async forms read the literal `action`/`method` attributes because `name="action"` submit controls shadow `form.action`; and an owner with completed work plus a pending coordination request no longer sees a misleading verification link. The second rule was already enforced by the existing verification endpoint. The critical exception badge now remains inline and does not obscure the issue link.

### Package status after audit

| Package | Status | Evidence / remaining note |
|---|---|---|
| FE-00 Audit and capability map | Verified | Inspected the V3 package files, source routes/templates/views, existing behavior and baseline tests before changing code. |
| FE-01 Visual system and shell | Verified | Responsive shell and styles remain in place; current mobile and tablet screenshots were reviewed. |
| FE-02 Dynamic board | Verified | Filters, priority/age sorting, board/list, current-page search, status-chart drilldown, query-preserving inspector and refreshed server data exercised. |
| FE-03 Resolution loops | Verified | Parent lifecycle, work-order lifecycle and required-order completion loops show distinct categorical states; compact loops appear on board cards. Reopened/cancelled cases retain honest labels. |
| FE-04 Issue inspector | Verified | Same-origin issue inspector shows lifecycle, current priority breakdown, departmental progress, AI panel when saved/authorized, event timeline, and eligible actions. Escape and browser Back restore board navigation. |
| FE-05 Resolution Explorer | Verified | Actual selectable SVG parent-to-department graph, real task labels/status, selected task detail and existing authorized action link; 9-task case renders the complete accessible list fallback. |
| FE-06 AI routing panel | Implemented; data-dependent | Existing admin-only saved score/reason panel and no-inference-on-GET behavior remain. Isolated browser data used AI disabled; no live provider request was made. V07 therefore remains unverified for live AI output. |
| FE-07 Priority and community impact | Verified | Existing server-calculated score and distribution rendered. Browser vote/unvote changed 1→2→1 affected users and 26→27→26 points using confirmed responses; repeated POST idempotence is covered by tests. |
| FE-08 Activity timeline | Verified | Bounded, role-scoped audit history rendered through route, assignment, start, completion, request, review and reporter verification. |
| FE-09 Async interactions and reporting | Verified | Progressive enhancement uses current Django POST routes; vote, acknowledge, assign, start and complete updated only after server-confirmed HTML. JS-disabled vote POST still worked; offline async failure showed feedback and retained the action without optimistic count changes. Complex routing/review/verification remain normal PRG. |
| FE-10 Role workspaces | Verified | Super Admin, Manager, Worker and Reporter experiences reviewed. Reporter dashboard now shows scoped counts, recent reports and direct verify action; manager and worker actions remain scoped. |
| FE-11 Command palette | Verified | Ctrl+K, text filtering, ArrowDown/Enter navigation and a role-authorized issue result were exercised. |
| FE-12 Analytics and exceptions | Verified | Real scoped status counts and actionable drilldown links work; exception links lead to existing review/issue routes. No analytics GET mutates workflow data. Heatmap remains omitted because no approved date-bucket metric exists. |
| FE-13 Motion and optional themes | Implemented; optional items deferred | State confirmation and small control transitions remain; reduced-motion emulation removes transitions/animations. Dark theme and Three.js are optional and were not added. |
| FE-14 Browser matrix and handover | Partially verified | 24-case results are listed below. The actual live-AI V07 path and actual browser 200% zoom remain unverified; this is not reported as a fully verified phase. |

### FE-14 acceptance matrix

Status keys: **Pass** = observed in the browser or covered by focused existing automated tests as noted; **Limited** = safe subset verified, with an explicit remainder; **Pending** = not demonstrated in this environment.

| ID | Result | Evidence |
|---|---|---|
| V01 Login, logout, role navigation | Pass | Browser login/logout and role nav exercised for Admin, Manager, Worker and Reporter; role destinations are server checked. |
| V02 Valid reporter issue and optional evidence | Pass | Existing browser review saved a valid report with PNG/PDF; current reporter dashboard and follow-through were rechecked. See earlier `v3-community-vote-390.png` and protected-evidence records under `/tmp/resolveloop-v3-evidence/browser-review/`. |
| V03 Invalid form/file | Pass | Blank title, invalid image/PDF and oversized image rejected with field feedback; no issue was created. Existing browser evidence and `issues/tests.py` upload tests. |
| V04 Duplicate join/continue | Pass | Existing browser duplicate review exercised both choices; automated tests cover revalidation and no duplicate save. |
| V05 Vote/unvote/repeat | Pass | Live browser confirmed 1→2→1 count and priority point updates; no-JS POST and repeat/idempotency tests also covered. |
| V06 Private and critical review | Pass | Private issue/evidence remained scoped; Critical issue stayed in manual review with AI disabled. Previous browser review and AI privacy tests. |
| V07 AI direct route/fallback | Limited | Automated mocked adapter/policy and fallback tests pass; admin UI is limited to saved sanitized result data. No live AI inference was run in this frontend audit, so real saved score/reason rendering remains unverified here. |
| V08 Admin routes two departments | Pass | Browser-created RL-0009 route produced Electrical and Facilities tasks; detail showed 0/2. Prior multi-department route evidence also exists. |
| V09 Manager acknowledge/assign | Pass | Browser manager acknowledged WO-0002 and assigned an eligible Electrical worker with deadline; server message and order state updated. |
| V10 Worker mobile start/complete | Pass | At 390px, the assigned worker started and completed WO-0002 with required remarks; the recorded completion appeared in the response. |
| V11 One of two tasks complete | Pass | RL-0001 initially showed 1/2 and remained active; it advanced only after the second order completed. |
| V12 All complete with pending request | Pass | Reporter saw 2/2 plus a generic coordination blocker, no request reason and no verify link; focused presentation test also asserts this. |
| V13 Approved collaboration/transfer | Pass | Admin approved pending transfer request 52 through the existing review form; source history remained and RL-0006 displayed replacement Electrical WO-0018. Request workflow tests cover collaboration approval too. |
| V14 Awaiting verification | Pass | RL-0001 showed 2/2 completed while parent remained Awaiting verification and open to reporter decision. |
| V15 Reporter accepts | Pass | Reporter accepted through the normal verification form; server returned RL-0001 Closed with accepted timestamp. |
| V16 Reporter rejects/rework | Pass | Prior synthetic browser journey requested rework and Super Admin planned the next attempt; workflow tests verify selected-order reset and retained history. |
| V17 Unauthorized direct routes/evidence | Pass | Earlier browser review received private-resource 404 and owner-vote 403; endpoint permission/workflow tests cover unauthorized actions and no mutation. |
| V18 Filters/pagination/inspector/Back | Pass | Current browser exercised status filter, list view, newest sort, local search, inspector state in query string and Back; pagination persistence is covered by tests. |
| V19 Command palette | Pass | Browser Ctrl+K, query, ArrowDown and Enter opened the matching issue; worker-scoped searches were previously checked. |
| V20 Analytics and exceptions | Pass | Admin chart used current counts; status link opened the correctly filtered Admin board; pending transfer/collaboration and critical/reopened exceptions linked to existing routes. |
| V21 Empty, long, many, cancelled | Pass | Reporter empty state, long-title card, 9-task accessible-list fallback, reopened and cancelled labels were rendered/reviewed; unit tests cover loop semantics. |
| V22 JS disabled and failed fetch | Pass | Separate JS-disabled browser context successfully used the normal vote POST. Offline async vote showed “Failed to fetch,” kept the same count and restored its enabled control. |
| V23 Theme, motion, zoom, keyboard | Limited | Keyboard navigation and reduced-motion emulation passed. Dark theme is optional. Tested the effective 720px CSS viewport and responsive reflow; actual browser 200% zoom control was unavailable, so that exact check remains pending. |
| V24 Responsive screenshots and visual criticism | Pass | Actual screenshots captured/reviewed at 1440×900, 1280×800, 1024×768, 768×1024, 390×844 and 320×760. Document width equaled viewport width; board-internal horizontal lane scrolling is intentional. A critical exception inline warning overlap was found and fixed. |

### Current workspace screenshot evidence

Screenshots from the isolated browser review are copied into `docs/frontend_v3/evidence/phase12/` (synthetic accounts/data only):

- Admin board: `admin-board-1440-final.png`, `admin-board-1280x800.png`, `admin-board-1024x768.png`, `admin-board-768x1024.png`, `admin-board-390x844-final.png`, `admin-board-320x760-final.png`.
- Actual selected departmental SVG: `admin-resolution-explorer-selected-1440-final.png`; full inspector: `admin-inspector-1440-final.png`.
- Analytics/exception center: `admin-analytics-1440-final.png`, `admin-analytics-390x844.png`.
- Role workspaces: `manager-workspace-1440.png`, `worker-workspace-390x844.png`, `reporter-dashboard-390x844-final.png`.
- Reporter lifecycle: `reporter-awaiting-verification-1440.png`, `issue-inspector-detail-1440-full.png`.

The 9-task explorer fallback and live vote/assignment/completion/verification flows were inspected in the DOM as well as via screenshots. Visual criticism found the mobile board toolbar compressed its title and search field at 390px; it now stacks vertically with a full-width search field, and the updated screenshot was reviewed. Browser console after the final page review: zero errors and zero warnings. One earlier 404 during the first async-vote attempt exposed the `form.action` name collision; after the fix and JS version bump, vote/unvote and all tested workflow forms posted to their existing endpoints successfully.

### Final implementation limits

Frontend V3 essential UI work is implemented and the scoped workflows above passed. FE-14 is **not** called fully verified because V07 live AI score/reason display and V23 actual 200% browser zoom are still pending. The app's AI flags remain off in the isolated review, no external inference was triggered, and no dark theme, date heatmap, Three.js, package, endpoint, migration, model, workflow rule or permission change was introduced.
