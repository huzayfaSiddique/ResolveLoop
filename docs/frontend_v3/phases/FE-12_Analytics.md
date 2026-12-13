# FE-12 — Interactive analytics, exceptions and activity heatmaps

**Outcome:** Transform actual scoped metrics into useful interactive visuals. Dependencies: FE-10, current dashboard/analytics/exception calculations. Heatmap is optional if required aggregate not already available or approved; do not invent data.

## Implementation
1. Inventory actual backend metrics. Maintain definitions: distinct parent total; active unresolved separate from awaiting verification and closed; closure rate closed/total, empty denominator labeled; work order counts separate from department issue involvement (overlap possible); average valid started-to-completed current attempt duration and closed-created duration, missing/negative excluded; manager departmental scope. Use current code as authority. No fake trends or productivity rankings.
2. Build visuals using native SVG/CSS/Canvas and readable HTML tables: status distribution, departmental workload, resolution duration if available, exception reasons/age and backlog. Prefer simple aligned bars for comparisons, exact labels and accessible table alternatives. Don't use 3D chart distortion. Charts use actual counts, date ranges and denominator. Handle zero/N/A without division errors.
3. Interactions: hover/focus tooltips, keyboard selection, filters via supported GET routes and links from chart segment to corresponding scoped queue where valid. If filtering only existing displayed data, label scope. Provide clear reset and as-of timestamp. No automatic live claims; backend exception monitoring is page-load based. Pending/critical exceptions must be visible and actionable; counts of overlapping reasons labeled, unique totals deduplicated by actual backend.
4. Heatmap: only use actual date-bucket counts (e.g. last 28 days) if scoped aggregate exists or read-only aggregation approved. Define timezone/date range, distinguish zero from missing, legend and accessible table; show day count on focus/tap; link to actual filtered queue if supported. Department/location grouping only if actual data and privacy policy permit. Do not expose private issue details through counts to unauthorized roles. If data unavailable, omit with documented gap; no generated heatmap.
5. Integrate into admin and manager workspace, not a giant dashboard of every possible chart. Prioritize next action. Test empty database and many records. Optimize scoped querysets if necessary with reviewed minimal non-behavioral changes; no new scheduler/model or predictive analytics.

## Files
Existing analytics/dashboard/exception templates; `components/analytics_chart.html`, `exception_queue.html`, `activity_heatmap.html` if approved; `static/js/analytics.js`, `static/css/analytics.css`; current scoped metrics context.

## Acceptance
- All counts/denominators match actual fixtures; multi-dept issue counted once at parent level.
- Overdue excludes completed/cancelled, critical and pending requests visible per existing rules; page GET no writes.
- Manager cannot see organization-wide private counts, raw data or unauthorized drill-down; zero/no-data safe.
- Chart keyboard/touch/tooltip/table alternatives and mobile layout; heatmap counts match actual date aggregation or explicitly deferred.

**Completion:** Useful, honest operational intelligence tied to actions, not decorative charts with fictional values.
