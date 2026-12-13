# V3 design and acceptance record

Owner requested implementation of the supplied V3 package on 2026-12-13. Existing frontend-only autonomous scope applies; backend/API/provider/security boundaries preserved. Source baseline b828809, current branch phase/12-frontend-v3.

## Concepts

Rendered `concepts/dispatch.html` and `concepts/control.html` at 1440 and 390px. Screenshots in `/tmp/resolveloop-v3-evidence/concept-*.png` are synthetic prototypes, not application evidence. Initial capture exposed missing UTF-8 declaration; added it and recaptured.

Dispatch uses a horizontal top bar, cool light canvas and horizontally aligned status lanes. Control uses a graphite rail, two-column board and persistent inspector. Dispatch is selected: lanes read in lifecycle order without competing rail; mobile can use vertical lanes; lighter surface makes form errors and task data easier to scan. Control's rail and fixed inspector reduce useful board width and make hierarchy less immediate. The selected reference is `concept-dispatch-1440.png` with mobile companion. Final composition must improve the prototype's sparse header and weak distinction between task completion and parent lifecycle.

No visual score is treated as completion evidence. Actual slice gate must pass before rollout. Reference sources already studied in V2: Linear issue creation/navigation, GOV.UK task-list labels and WCAG reflow/keyboard guidance; V3 adapts those interaction patterns, not their brand assets.

## Package tracker

FE-00: Implemented, baseline browser and 136 tests pass. FE-01: In progress. FE-02–FE-14: Pending. Core gate: admin board + multi-department issue + loop + inspector + actual allowed action + mobile.

## Evidence policy

Screenshots remain local under `/tmp/resolveloop-v3-evidence`; only synthetic review data is used. Optional heatmap, dark theme and 3D can be deferred per V3 plan; core features cannot be called complete without functional and browser checks.
