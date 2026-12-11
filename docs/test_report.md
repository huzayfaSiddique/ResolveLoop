# ResolveLoop integration test report

**Phase:** 10 — Testing, UI polish, demonstration and viva
**Report date:** 2026-12-11
**Environment:** Python 3.14.4, Django 5.2.20, Pillow 13.0.0, SQLite
**Branch baseline:** `phase/10-demo` from integrated `main` at `de5b8fb` (Phase 09 PR #9)
**Status:** Implementation verified; live browser/visual behavior remains unverified because of the documented environment limitation.

## Regression matrix

The matrix maps the approved Phase 10 scenarios to automated tests or setup commands. “Covered” means a named test exercises the behavior; it does not claim production concurrency or deployment guarantees.

| ID | Scenario | Evidence | Status |
|---|---|---|---|
| T01 | Fresh install and migrations | Temporary clean checkout: pinned requirements installed, fresh SQLite migrated, `check` and migration drift passed, all migrations applied | Passed |
| T02 | Registration, authentication and logout | `accounts.tests.SignupAndAuthenticationTests` | Covered |
| T03 | Role escalation attempts | `test_signup_assigns_reporter_only_ignoring_privilege_fields`; `test_admin_user_form_requires_exactly_one_role` | Covered |
| T04 | Department isolation | `test_manager_scope_follows_department_orders`; `test_manager_and_worker_dashboards_filter_to_their_own_orders` | Covered |
| T05 | Worker isolation | `test_only_assigned_worker_can_start_and_repeat_start_is_rejected`; `test_http_lifecycle_and_evidence_are_scoped` | Covered |
| T06 | Public/private directory and evidence | `test_ordinary_users_see_visible_issues_and_own_private_only`; `test_another_reporter_cannot_see_private_issue_or_evidence`; `test_private_closed_and_awaiting_verification_issues_are_excluded` | Covered |
| T07 | CRUD and form validation | `test_owner_can_edit_only_before_routing`; `test_delete_requires_admin_and_confirmation_post`; reporter form validation tests | Covered |
| T08 | Optional and invalid evidence | `test_photo_and_pdf_are_validated_and_private_evidence_is_protected`; `test_bad_image_pdf_and_oversized_uploads_are_rejected` | Covered |
| T09 | Voting | `test_votes_are_idempotent_owner_blocked_and_rejected_after_close`; `test_vote_endpoint_requires_post_and_csrf` | Covered |
| T10 | Duplicate detection | `DuplicateSuggestionTests`; `Phase08IntakeAndBoardTests` | Covered |
| T11 | Manual routing lifecycle | `test_full_manual_lifecycle_records_statuses_and_audit`; `test_http_lifecycle_and_evidence_are_scoped` | Covered |
| T12 | AI direct routing | Phase 07 integrated real evaluation `docs/evaluations/clef_integrated_20261210_151149.json`; `test_eligible_clear_result_creates_one_unassigned_ai_order` | Existing real evaluation and mocked workflow covered; no new live inference run in Phase 10 |
| T13 | AI fallback and privacy | `test_model_failure_and_critical_issue_stay_in_manual_review`; `test_private_issue_is_saved_and_reviewed_without_external_inference`; classifier adapter tests | Covered |
| T14 | Assignment eligibility and deadline | `test_assignment_checks_acknowledgement_worker_scope_availability_and_deadline`; `test_reassignment_and_deadline_change_require_a_reason` | Covered |
| T15 | Legal transitions and repeated actions | `test_repeated_route_is_rejected_without_duplicate_order_or_event`; repeated start and completion workflow tests | Covered |
| T16 | Single-order completion and reporter verification | `test_full_manual_lifecycle_records_statuses_and_audit`; `test_verification_rejects_wrong_actor_invalid_state_self_and_missing_reason` | Covered |
| T17 | Multi-order completion | `test_multi_department_parent_waits_for_every_required_order_before_verification` confirms first-order completion does not permit closure and final completion enters verification; multi-order request tests | Covered |
| T18 | Transfer | `test_transfer_approval_cancels_source_and_preserves_request_audit`; `test_manager_transfer_request_moves_scope_after_admin_approval` | Covered |
| T19 | Collaboration | `test_collaboration_approval_adds_target_order_and_capacity_adds_none` | Covered |
| T20 | Capacity | `test_collaboration_approval_adds_target_order_and_capacity_adds_none`; request rejection tests | Covered |
| T21 | Rejection and rework | `test_reporter_rejection_requires_reason_then_reopens_without_closing`; `test_rework_resets_only_selected_completed_order_and_retains_completion_history` | Covered |
| T22 | Zero or cancelled required orders | `test_all_cancelled_orders_sync_to_pending_review_and_request_blocks_it`; `test_sync_respects_pending_requests_reopened_and_closed_statuses` | Covered |
| T23 | Dynamic priority | `PriorityCalculationTests`; `Phase08IntakeAndBoardTests` | Covered |
| T24 | Exceptions | `Phase09MonitoringTests` strict thresholds, overdue exclusions and read-only dashboard tests | Covered |
| T25 | Analytics | `test_admin_metrics_count_parents_once_and_skip_invalid_durations`; `test_manager_analytics_include_only_department_metrics`; zero-safe metrics test | Covered |
| T26 | CSRF, object IDs, GET actions and protected files | CSRF vote/start tests; GET action restrictions; cross-department 404 and private evidence tests | Covered |
| T27 | Navigation and empty states | `Phase10PresentationAcceptanceTests.test_navigation_and_role_dashboards_render_useful_empty_states`; list search/pagination tests | Covered |
| T28 | Audit history | lifecycle, route, request, verification, rework and duplicate workflow tests assert retained events | Covered |
| T29 | Safe deactivation | `DepartmentDeactivationAdminTests`; sole-manager/assigned-worker admin guard tests | Covered |
| T30 | Model unavailability and manual fallback | `test_ai_disabled_does_not_call_classifier_and_keeps_manual_creation`; provider failure tests | Covered |

## Verification commands and results

| Command | Result |
|---|---|
| `.venv/bin/python manage.py test --verbosity 1` (baseline before Phase 10 changes) | Passed: 129 tests |
| `.venv/bin/python manage.py test issues.test_seed_demo issues.test_phase10 issues.test_workflow.WorkflowTests.test_multi_department_parent_waits_for_every_required_order_before_verification --verbosity 1` | Passed: 6 tests |
| `python manage.py migrate` in isolated fresh checkout | Passed: all schema migrations applied to a new temporary SQLite DB |
| `python manage.py check` in isolated fresh checkout | Passed: no issues |
| `python manage.py makemigrations --check --dry-run` in isolated fresh checkout | Passed: no changes detected |
| `python manage.py seed_demo` in isolated fresh checkout | Passed: 13 synthetic accounts created; generated passwords captured and suppressed |
| `python manage.py test --verbosity 1` in isolated fresh checkout | Passed: 135 tests |
| `python manage.py showmigrations` in isolated fresh checkout | Passed: every listed migration applied |
| `python -m compileall -q issues config` | Passed |
| `git diff --check` | Passed |
| Live browser/visual check | Unverified: browser automation unavailable; prior local bind denied with `[Errno 1] Operation not permitted`. Django Client is the functional substitute, not proof of visual/network behavior. |

## Limitations

- The Phase 07 integrated Cloudflare evaluation is existing evidence, not a Phase 10 re-run. It used synthetic cases and passed the approved gate; automatic routing remains disabled by default. Ordinary tests mock HTTP and do not call Cloudflare.
- SQLite tests do not certify production-grade concurrent locking. No deployment, malware scanning or production security claim is made.
- The demo seed command must only be used on an empty local development database. It refuses populated databases and does not reset them.
- A live browser demonstration and visual rehearsal were not performed here. The project records a prior loopback bind denial (`[Errno 1] Operation not permitted`) and this environment has no browser automation tool; run the supplied walkthrough from the user's local terminal.
