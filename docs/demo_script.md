# ResolveLoop demonstration script

**Target length:** 7–10 minutes. Use only the local synthetic dataset created with `python manage.py seed_demo`. Do not use real reports, names, images, secrets or organization data. The seed command displays generated account passwords once; keep them in a local password manager or recreate the disposable demo database if they are lost.

## Before presenting

1. On a disposable local database, complete the README setup and run `python manage.py seed_demo` while `DEBUG=True`.
2. Start Django locally and sign in with the generated `demo_admin` account.
3. Keep `RESOLVELOOP_AI_ENABLED` and `RESOLVELOOP_AUTO_ROUTE_ENABLED` at their default `False` values. The demo walkthrough uses manual review and does not transmit its complaint text to Cloudflare.
4. Use the generated demo account credentials to change roles during the walkthrough. The demo accounts are synthetic and must not be reused outside the local presentation.

## Walkthrough

### 1. Product and roles — 1 minute

Explain the lifecycle: reporters submit issues, a Super Admin routes work, department managers assign workers, and the original reporter verifies completion. Point out that a parent Issue can own multiple WorkOrders. Show the role-aware navigation and note that signup grants Reporter only.

### 2. Review and routing — 1 minute

As `demo_admin`, open the admin dashboard. Show the visible network printer issue awaiting review and the computer issue with its existing IT work order. Open the route page for the printer and route it to IT. Explain that routing is a human decision in this demo and the model cannot assign a worker or close an issue.

### 3. Department work and coordination — 2 minutes

Open the classroom air-conditioning issue. Show that one of its two required orders is complete while the other remains pending; the parent is still unresolved. Open the pending transfer, collaboration and capacity examples in the exception center. Explain that requests are audit records and require Super Admin review before they change work ownership.

### 4. Assignment and completion — 2 minutes

As the IT manager, acknowledge and assign the printer task routed in Step 2. Sign in as that worker, start the task, and submit completion remarks. Return as the printer's reporter, show the parent entering verification, and accept the resolution to close it. This demonstrates the complete manual lifecycle with live POSTs.

### 5. Rework and monitoring — 1–2 minutes

Show the rejected noticeboard issue in Reopened status and explain that the reporter provided a reason. Show the overdue Facilities order and the Super Admin/manager exception dashboards. Open analytics as Super Admin, then as a manager and compare the department-only counts. Try the analytics URL as a Reporter or Worker and show the server-side denial.

### 6. Privacy and scope — 1 minute

Show the private supply-room issue as its reporter, then try it as another reporter and confirm it is not exposed. Explain that private and reporter-marked critical reports bypass external inference. Organization-visible free text can still contain sensitive content, so the demo uses synthetic text and the provider remains optional.

## Close

Summarize the four roles, explicit routing, multi-department work, community duplicate/priority support and human verification. State that this is a course MVP using local SQLite, not an emergency response system or production service. Describe any unverified visual/browser checks accurately.
