# Solar360 SaaS Platform — Implementation Plan v1.0 (FROZEN)

## Document Control
- **Product:** Solar360 — Solar EPC Management SaaS
- **Plan Version:** 1.0 FROZEN
- **Date:** December 2026
- **Status:** Approved for execution
- **Source Requirements:** Solar360_SaaS_Requirements_Baseline_v1.0_FROZEN.docx

---

## Core Design Principle
Every task delivers a **complete vertical slice**: working API endpoint + fully rendered UI screen + tests. Nothing is "backend-ready, UI pending." A real user must be able to demo the feature end-to-end the moment a task is marked done.

---

## Technology Stack

| Layer | Choice | Rationale |
|---|---|---|
| Frontend framework | React 18 + TypeScript + Vite | Current standard; fast HMR; PWA support via vite-plugin-pwa |
| UI component base | shadcn/ui + Tailwind CSS | Accessible, unstyled-by-default, composable; full brand control |
| State management | TanStack Query (React Query) | Server-state caching, background refresh, optimistic updates |
| Forms | React Hook Form + Zod | Type-safe validation; pairs perfectly with shadcn/ui form primitives |
| Offline storage | Dexie.js (IndexedDB wrapper) | Simple API for offline survey queue and photo blobs |
| PWA | vite-plugin-pwa + Workbox | Service worker, offline caching, background sync |
| Maps | Google Maps JS API | GPS capture + site pin display |
| Backend framework | Python 3.12 + FastAPI | Async, type-safe, modular |
| ORM + migrations | SQLAlchemy 2.0 async + Alembic | Declarative models, async sessions, migration history |
| Database | PostgreSQL 16 + RLS | Row-level tenant isolation enforced at DB layer |
| PDF generation | WeasyPrint + Jinja2 | HTML/CSS templates; designers can edit without Python knowledge |
| Auth | Amazon Cognito | RS256 JWT; custom attributes for tenant_id and role |
| Object storage | Amazon S3 | Photos, PDFs, attachments; pre-signed URLs |
| Notifications | AWS SES (email) + SNS (SMS) | Transactional alerts and reminders |
| Payments | Razorpay | Subscription billing; hosted page; webhooks |
| Hosting | AWS ECS Fargate + RDS + CloudFront | Managed, scalable, no server ops |
| IaC | AWS CDK (TypeScript) | Infra versioned alongside code |

---

## Architecture

```
Browser / PWA (Mobile + Desktop)
├── React 18 + TypeScript (shadcn/ui + Tailwind)
├── TanStack Query (server state + cache)
├── React Hook Form + Zod (validation)
├── Dexie.js IndexedDB (offline survey queue)
└── Workbox Service Worker (cache + background sync)

AWS
├── CloudFront (CDN + HTTPS)
├── ECS Fargate — FastAPI Modular Monolith
├── RDS PostgreSQL 16 (RLS tenant isolation)
├── S3 (photos, PDFs, files)
├── Amazon Cognito (JWT auth)
├── AWS SES (email)
├── AWS SNS (SMS)
├── Secrets Manager
└── CloudWatch (logs + metrics)
```

**Key architectural decisions:**
- Shared PostgreSQL schema with `tenant_id` column + PostgreSQL Row-Level Security (RLS) for isolation
- FastAPI modular monolith with domain modules: tenants, leads, proposals, surveys, projects, inventory, design, commissioning, amc
- Vite PWA for frontend; Dexie.js + Background Sync for offline survey drafts
- WeasyPrint + Jinja2 HTML templates for PDF generation
- Two DB roles: `alembic_admin` (superuser, runs migrations), `app_user` (non-superuser, RLS enforced)

---

## Project Structure

```
solar360/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── security.py
│   │   │   ├── database.py
│   │   │   ├── dependencies.py
│   │   │   └── exceptions.py
│   │   ├── modules/
│   │   │   ├── tenants/
│   │   │   ├── auth/
│   │   │   ├── leads/
│   │   │   ├── customers/
│   │   │   ├── proposals/
│   │   │   ├── surveys/
│   │   │   ├── projects/
│   │   │   ├── inventory/
│   │   │   ├── design/
│   │   │   ├── commissioning/
│   │   │   └── amc/
│   │   ├── shared/
│   │   │   ├── models.py
│   │   │   ├── pagination.py
│   │   │   ├── s3.py
│   │   │   └── pdf.py
│   │   └── templates/pdf/
│   ├── migrations/
│   └── tests/
│       └── security/
├── frontend/
│   ├── src/
│   │   ├── components/ui/
│   │   ├── components/shared/
│   │   │   ├── PageHeader.tsx
│   │   │   ├── DataTable.tsx
│   │   │   ├── StatusBadge.tsx
│   │   │   ├── EmptyState.tsx
│   │   │   ├── ErrorBanner.tsx
│   │   │   ├── OfflineIndicator.tsx
│   │   │   ├── ConfirmDialog.tsx
│   │   │   └── PageSkeleton.tsx
│   │   ├── lib/
│   │   │   ├── api.ts
│   │   │   ├── auth.ts
│   │   │   ├── offlineQueue.ts
│   │   │   └── utils.ts
│   │   ├── modules/
│   │   ├── pages/
│   │   └── App.tsx
│   └── public/
└── infra/
```

---

## Universal UI Patterns (enforced from Task 1 onwards)

```
Every list page:          PageHeader + filter bar + DataTable + EmptyState + pagination
Every form:               Card layout + React Hook Form + Zod + inline field errors + Save/Cancel
Every loading state:      Skeleton loaders (never spinners on full pages)
Every API error:          ErrorBanner component (dismissible, human-readable, never raw JSON)
Every status:             StatusBadge component (colour-coded pill, consistent across all modules)
Every destructive action: Confirmation dialog before execution
Mobile screens:           Full-width stacked layout, 44px min touch targets, bottom-anchored CTAs
```

**Brand tokens:**
- Primary blue: `#1e40af`
- Accent amber: `#f59e0b`
- Semantic: success green, warning amber, error red, neutral greys

---

## User Roles

| Role | Permissions |
|---|---|
| PLATFORM_ADMIN | Manages tenants; no access to tenant business data |
| TENANT_ADMIN | Full access within own tenant; user management |
| SALES | Leads, customers, proposals |
| SURVEY_ENGINEER | Surveys (online + offline) |
| DESIGN_ENGINEER | Design records, BoM |
| PROCUREMENT | Inventory catalogue, stock movements, allocations |
| PROJECT_MANAGER | Projects, milestones, tasks; approves surveys/designs/commissioning |
| TECHNICIAN | Installation checklists, work orders |
| READ_ONLY | Read access to all tenant data; no writes |

---

## API Error Response Contract

All errors follow this shape — no raw tracebacks ever returned to clients:

```json
{
  "error": {
    "code": "CAPACITY_MISMATCH",
    "message": "Human-readable message safe to show in the UI",
    "request_id": "uuid",
    "details": {}
  }
}
```

---

## Reference Number Formats

| Entity | Format | Example |
|---|---|---|
| Lead | `LD-{YYYY}-{5-digit seq}` | `LD-2025-00001` |
| Proposal | `QT-{YYYY}-{seq}` | `QT-2025-00001` |
| Survey | `SV-{YYYY}-{seq}` | `SV-2025-00001` |
| Project | `PJ-{YYYY}-{seq}` | `PJ-2025-00001` |
| Design Record | `DR-{YYYY}-{seq}` | `DR-2025-00001` |
| AMC Contract | `AMC-{YYYY}-{seq}` | `AMC-2025-00001` |

---

## S3 Key Structure

```
tenants/{tenant_id}/
  proposals/{proposal_id}/v{version}.pdf
  surveys/{survey_id}/photos/{photo_id}.jpg
  design/{design_id}/attachments/{filename}
  commissioning/{record_id}/v{version}.pdf
  exports/{timestamp}/tenant-export.zip
```

---

## Database Index Strategy

Every tenant-scoped table must have composite indexes:
- `(tenant_id, status)` — list/filter queries
- `(tenant_id, owner_id)` — assignment queries
- `(tenant_id, customer_id)` — customer-scoped queries
- `(tenant_id, project_id)` — project-scoped queries

---

## PDF Disclaimer Texts (verbatim, non-negotiable)

- **Proposals:** "This proposal contains indicative estimates only and does not constitute a guarantee of system performance, energy generation, or government subsidy eligibility."
- **Commissioning reports:** "This report documents observations made during the commissioning process. It does not substitute for a statutory electrical inspection or sign-off by a licensed electrical contractor as required under applicable regulations."
- **Survey GPS label:** "Approximate location captured via GPS. This is not a substitute for a physical site measurement."
- **Design clearance — structural:** "I confirm structural suitability has been reviewed and approved by a qualified engineer."
- **Design clearance — electrical:** "I confirm electrical design complies with applicable standards and has been reviewed by a licensed electrical contractor."

---

## Delivery Roadmap

| Phase | Tasks | Duration |
|---|---|---|
| Foundation | 1–3 | 2 weeks |
| MVP Core | 4–12 | 9 weeks |
| R2 | 13–15 | 5 weeks |
| R3 | 16–18 | 5 weeks |
| Hardening & Launch | 19–20 | 2 weeks |
| **Total** | **20 tasks** | **~23 weeks** |

---

## Task Status Tracker

| Task | Title | Phase | Status |
|---|---|---|---|
| 1 | Monorepo Scaffold, Design System, and CI | Foundation | ✅ Done |
| 2 | Database Foundation — Multi-Tenant Schema, RLS, Alembic | Foundation | 🔲 Pending |
| 3 | Authentication — Login, Token Flow, Route Guards | Foundation | 🔲 Pending |
| 4 | Tenant Onboarding and User Administration | MVP Core | 🔲 Pending |
| 5 | Lead Management — Capture, Pipeline, Activity | MVP Core | 🔲 Pending |
| 6 | Customer and Site Records — Lead Conversion | MVP Core | 🔲 Pending |
| 7 | Proposal Drafting, Versioning, PDF Generation | MVP Core | 🔲 Pending |
| 8 | GPS Site Survey — Online Flow | MVP Core | 🔲 Pending |
| 9 | Offline Survey Drafts — PWA and Sync | MVP Core | 🔲 Pending |
| 10 | Project Management — Milestones, Tasks, Status | MVP Core | 🔲 Pending |
| 11 | Inventory Management — Catalogue, Stock, Allocations | MVP Core | 🔲 Pending |
| 12 | Role-Appropriate Dashboards, Global Search, CSV Export | MVP Core | 🔲 Pending |
| 13 | Solar Design Records and BoM | R2 | 🔲 Pending |
| 14 | Serialized Equipment and Warranty Tracking | R2 | 🔲 Pending |
| 15 | Installation Checklists and Commissioning Records | R2 | 🔲 Pending |
| 16 | AMC and Maintenance Contract Management | R3 | 🔲 Pending |
| 17 | Subscription Plan Enforcement and Tenant Billing | R3 | 🔲 Pending |
| 18 | Advanced Analytics Dashboard | R3 | 🔲 Pending |
| 19 | Security Hardening, Observability, Disaster Recovery | Hardening | 🔲 Pending |
| 20 | Mobile UX Polish, Accessibility, Pilot Launch | Hardening | 🔲 Pending |

---

## Task 1: Monorepo Scaffold, Design System Foundation, and CI

**Objective:** Both backend and frontend run locally from a single `docker compose up`. The design system is live with every shared component built, documented, and visually verified.

**Backend:**
- Poetry + FastAPI + SQLAlchemy 2.0 async + Alembic + Pydantic v2
- `GET /api/health` → `{"status": "ok", "version": "0.1.0", "environment": "local"}`
- Global exception handler: structured JSON errors, never raw tracebacks
- Structured JSON logging (method, path, status, duration, request_id)

**Frontend:**
- Vite + React 18 + TypeScript; shadcn/ui + Tailwind; TanStack Query; React Hook Form + Zod; React Router v6; Axios
- Shared components: `PageHeader`, `DataTable`, `StatusBadge`, `EmptyState`, `ErrorBanner`, `OfflineIndicator`, `ConfirmDialog`, `PageSkeleton`
- Brand tokens in `tailwind.config.ts`
- `/design-system` route showing all components in all states
- `vite-plugin-pwa` configured with app manifest

**Infra:**
- `docker-compose.yml`: postgres:16 + api + frontend
- GitHub Actions CI: Ruff + ESLint + mypy + tsc + tests + build

**Tests:** Health endpoint returns 200. All shared components render without errors. CI passes from scratch.

**Demo:** `docker compose up` → `/design-system` shows all components with Solar360 branding; health endpoint returns JSON.

---

## Task 2: Database Foundation — Multi-Tenant Schema, RLS, and Alembic

**Objective:** PostgreSQL schema enforces tenant isolation at the database layer. Cross-tenant data invisibility provable before any business module is built.

**Backend:**
- `TenantScopedModel` abstract base: `id` (UUID PK), `tenant_id` (UUID, indexed), `created_at`, `updated_at`
- `Tenant` table (not tenant-scoped): `id`, `name`, `slug`, `status`, `plan`, `logo_s3_key`, `settings` (JSONB)
- `get_db()` dependency sets `app.current_tenant_id` PostgreSQL session variable
- Two Alembic DB URLs: `DATABASE_URL_ADMIN` (superuser), `DATABASE_URL_APP` (app_user, RLS enforced)
- Alembic revision: creates `app_user` role, enables RLS, defines `enable_rls(table)` helper

**Frontend:**
- `useTenant()` context hook
- App shell: top nav + collapsible sidebar + main content area
- `PageSkeleton` while tenant context loads
- 404 and 500 error pages

**Tests:** Cross-tenant row visibility test. `get_db()` raises without tenant context. App shell skeleton resolves.

---

## Task 3: Authentication — Login, Token Flow, and Route Guards

**Objective:** Real users log in, see their role-appropriate home page, and every protected route rejects unauthenticated access.

**Backend:**
- Cognito User Pool: `custom:tenant_id`, `custom:role` attributes
- `core/security.py`: JWKS cache (1-hour TTL), RS256 JWT decode
- `get_current_user()`, `get_current_tenant()`, `require_role(*roles)` dependencies
- `GET /api/auth/me` → user + tenant info

**Frontend:**
- Login page: logo, email + password, inline error, loading state
- Token in memory (not localStorage); Axios interceptor retries on 401
- `<ProtectedRoute roles={[...]}>` HOC
- Logout clears session; password forgot flow via Cognito OTP

**Tests:** Valid JWT → user data returned. Expired JWT → interceptor retries. Wrong role → permission EmptyState. Logged-out URL → redirect to `/login`.

---

## Task 4: Tenant Onboarding and User Administration

**Objective:** Platform admin creates/manages tenants. Tenant admin invites and manages users within their own tenant only.

**Backend:**
- `/api/v1/admin/tenants/` CRUD (platform admin only)
- `User` model; `/api/v1/users/` endpoints; invite via Cognito + SES

**Frontend:**
- Platform admin: Tenant Management page with DataTable, Create Tenant slide-over, suspend confirmation
- Tenant admin: Team Management page with invite modal, role descriptions, deactivated tab

**Tests:** Cross-tenant user management blocked. Duplicate email error. Deactivated user rejected on next API call. Platform admin cannot read tenant business data.

---

## Task 5: Lead Management — Capture, Pipeline, and Activity

**Objective:** Sales user captures leads, moves them through the pipeline, logs notes, and sees a full activity timeline.

**Backend:**
- `Lead` model with reference auto-generation
- `LeadActivity` model
- Status machine: `New → Contacted → Qualified → Site Survey Scheduled → Proposal Sent → Won → Lost`
- Duplicate detection (warning, not block)

**Frontend:**
- Lead List: PageHeader + filter bar (status chips, owner, source, date, search) + DataTable
- New Lead slide-over (no navigation away); real-time duplicate warning
- Lead Detail: left column (info + status stepper) + right column (activity timeline + notes)

**Tests:** Invalid status transitions blocked. Duplicate warning returns match details. Activity recorded on every change.

---

## Task 6: Customer and Site Records — Lead Conversion

**Objective:** One-click lead conversion creates Customer + Site with no re-entry.

**Backend:**
- `Customer` and `Site` models
- `POST /api/v1/leads/:id/convert` — atomic transaction; 409 if already converted

**Frontend:**
- Two-panel conversion modal (lead preview left, editable form right)
- Customer List + Customer Detail (tabs: Sites, Projects)
- Site cards with Google Maps static thumbnails + map pin picker

**Tests:** Conversion creates identical data. Second conversion returns 409. Multiple sites per customer.

---

## Task 7: Proposal Drafting, Versioning, and PDF Generation

**Objective:** Build proposals with live pricing, generate branded PDFs, track revisions, record acceptance.

**Backend:**
- `Proposal` + `ProposalLineItem` models; server-side total computation
- Versioning via `/revise` endpoint (clones, locks previous)
- WeasyPrint PDF → S3 → 1-hour pre-signed URL
- Disclaimer text verbatim in every PDF

**Frontend:**
- Two-column builder: line item editor (left) + live pricing summary + actions (right)
- Auto-save every 30 seconds
- Version history slide-over

**Tests:** Arithmetic correct to 2dp. Revision locks previous. Accepted proposal is immutable. PDF contains disclaimer.

---

## Task 8: GPS Site Survey — Online Flow

**Objective:** Survey engineer fills structured form on mobile, captures GPS, attaches photos, submits.

**Backend:**
- `Survey` + `SurveyPhoto` models
- Pre-signed S3 PUT URL for photo upload; register S3 key after upload
- Status transitions: Scheduled → Draft → Submitted → Returned → Approved

**Frontend:**
- Mobile-first survey form: GPS capture (accuracy indicator), roof details, obstructions, electrical, photos, notes
- Fixed bottom action bar (Save Draft + Submit)
- Survey Detail (PM view): read-only cards, GPS map embed, photo lightbox, Approve/Return actions

**Tests:** GPS accuracy stored. Status transitions enforced. Approved survey immutable. Photos via pre-signed URLs only.

---

## Task 9: Offline Survey Drafts — PWA and Sync

**Objective:** Survey form works with zero connectivity; auto-syncs when connectivity returns; user always knows sync state.

**Backend:**
- `PUT /api/v1/surveys/:id/sync` — idempotent upsert; returns `{server_version, conflict: bool}`
- `POST /api/v1/surveys/:id/photos/batch-register`

**Frontend:**
- Dexie.js: `pendingSurveys` + `pendingPhotos` tables
- `submitSurveyOfflineSafe()`: online → POST direct; offline → IndexedDB
- Background Sync (Chrome/Android) + manual flush on `online` event + `visibilitychange` (iOS Safari)
- `OfflineIndicator`: pending count + per-item status + conflict resolution UI

**Tests:** Offline save → IndexedDB record. Network restore → auto-sync. 409 → conflict UI. Failed → error + Retry.

---

## Task 10: Project Management — Milestones, Tasks, and Status

**Objective:** Project manager creates project, plans milestones, assigns tasks, tracks progress. Status reflects ground truth.

**Backend:**
- `Project`, `Milestone`, `ProjectTask` models
- Commissioning guard: validates all mandatory milestones Complete before allowing Commissioned status
- Milestone templates from tenant settings

**Frontend:**
- Project List with % complete column
- Project Detail: horizontal milestone timeline (card-based, accordion tasks), right sidebar (project info + quick links)
- Project creation slide-over with template apply option

**Tests:** Commissioning guard blocks incomplete milestones. Task assignment tenant-scoped. Search correct.

---

## Task 11: Inventory Management — Catalogue, Stock, and Allocations

**Objective:** Store user maintains catalogue, records stock movements with full traceability, sees accurate balances.

**Backend:**
- `Supplier`, `Item`, `SupplierItem`, `StockTransaction` (append-only ledger), `StockBalance` view, `ProjectAllocation`
- Soft validation on over-issue

**Frontend:**
- Four-tab layout: Stock Balance, Stock Movements, Catalogue, Suppliers
- Record Movement modal (fields change by type)
- Project Allocation sidebar on Project Detail

**Tests:** Balance sum-correct. Transactions immutable. Over-issue returns 422 with balance detail.

---

## Task 12: Role-Appropriate Dashboards, Global Search, and CSV Export

**Objective:** Role-tailored dashboard on login; global search finds any record instantly.

**Backend:**
- Dashboard aggregation endpoints per role
- PostgreSQL `tsvector` full-text search
- CSV export endpoints (role-limited, filter-respecting)

**Frontend:**
- Role-conditional widget grid (Sales / PM / Store / Admin views)
- `Cmd/Ctrl + K` CommandDialog global search
- Export CSV button on list pages

**Tests:** Widgets tenant-scoped. Search tenant-scoped. CSV matches filters. Read-only cannot export.

---

## Task 13: Solar Design Records and BoM (R2)

**Objective:** Versioned design records with server-validated capacity arithmetic, attachments, and auto-generated BoM.

**Backend:**
- `DesignRecord` + `DesignAttachment` models
- Capacity validation: `panel_qty × wattage / 1000 = dc_capacity ± 1%`
- Approve guard: both clearance confirmations required
- BoM auto-generation with catalogue linking

**Frontend:**
- Design Record page: live capacity calculation preview, explicit clearance checkboxes (not pre-checked), attachment slots, BoM table post-approval
- Version history side panel

**Tests:** Capacity mismatch → 422. Approve without clearances → 422. BoM links correctly.

---

## Task 14: Serialized Equipment and Warranty Tracking (R2)

**Objective:** Every installed equipment piece is traceable by serial number and warranty dates.

**Backend:**
- `EquipmentAsset` model; bulk registration endpoint; warranty expiry query
- Duplicate serial within tenant → 422

**Frontend:**
- Asset Register tab on Project Detail; bulk entry modal with clipboard paste
- Warranty expiry colour coding (green/amber/red)
- Dashboard warranty alert widget

**Tests:** Duplicate serial → 422 with conflicting project. Warranty expiry query correct.

---

## Task 15: Installation Checklists and Commissioning Records (R2)

**Objective:** Technician completes mobile checklist with photos; PM enters test results; system generates locked PDF and advances project to Commissioned.

**Backend:**
- `InstallationChecklist`, `ChecklistItem`, `CommissioningRecord` models
- Approval guard: required items complete + customer acceptance date set
- On approval: generate PDF → S3 → update project status to Commissioned

**Frontend:**
- Mobile-first checklist: large checkboxes, required badges, photo per item, progress bar
- Commissioning Record: test result fields with units, customer acceptance section
- "Approve & Generate Report" button → PDF download

**Tests:** Required items block approval. Missing acceptance blocks approval. Project → Commissioned on approval. PDF contains disclaimer.

---

## Task 16: AMC and Maintenance Contract Management (R3)

**Objective:** Maintenance contracts with auto-generated schedules, mobile work orders, and service history.

**Backend:**
- `AMCContract`, `PlannedVisit`, `ServiceWorkOrder`, `NotificationLog` models
- Schedule auto-generation on contract activation
- APScheduler reminder job → SES email; failed delivery logged

**Frontend:**
- AMC List + Detail (Visit Schedule / Work Orders / Service History tabs)
- Mobile-first Work Order page
- Notification Log page (Tenant Admin)

**Tests:** Visits generated at correct frequency. Work order requires customer acknowledgement. Notification log records failures.

---

## Task 17: Subscription Plan Enforcement and Tenant Billing (R3)

**Objective:** Plan limits enforced at API level; tenants see usage; billing transitions automated.

**Backend:**
- `SubscriptionPlan`, `TenantSubscription` models
- Enforcement middleware: 402 with upgrade URL on limit hit
- Suspended tenant: GET allowed, POST/PUT/DELETE returns 402
- Razorpay webhook handler (HMAC validated)
- APScheduler grace period → Suspended transition

**Frontend:**
- Billing page: usage meters, plan comparison cards, billing history
- Full-screen upgrade prompt on limit hit
- Suspended tenant banner across all pages

**Tests:** N+1 user → 402. Suspended POST → 402. Webhook updates status. Grace period fires correctly.

---

## Task 18: Advanced Analytics Dashboard (R3)

**Objective:** Conversion funnels, cycle times, utilization, and SLA metrics with date range filtering and XLSX export.

**Backend:**
- PostgreSQL CTE analytics endpoints: lead-funnel, project-cycle-time, material-utilization, service-sla, revenue-pipeline
- XLSX export via openpyxl (multi-sheet)

**Frontend:**
- Analytics page (Tenant Admin + PM only)
- Date range picker refetches all widgets simultaneously
- Recharts: FunnelChart, LineChart, BarChart, stat cards
- Skeleton loaders + EmptyState + error retry per widget

**Tests:** Conversion rates mathematically correct. Date range filter works. Empty period returns `[]` not error. XLSX has correct sheets.

---

## Task 19: Security Hardening, Observability, and Disaster Recovery

**Objective:** Every security and reliability NFR met before pilot onboarding.

**Backend:**
- `bandit` in CI (fail on medium+); `slowapi` rate limiting; security headers middleware
- Automated cross-tenant penetration test suite in `tests/security/`
- AWS Secrets Manager for all secrets
- Structured logs with PII redaction (`sanitize_log()` helper)
- CloudWatch metrics + alarms; `GET /api/health/detailed`
- RDS backup + restore drill documented in `docs/runbook.md`
- Tenant data export endpoint (NDJSON ZIP)

**Frontend:**
- Session expiry modal (not silent redirect)
- Audit log page (`/settings/audit-log`, Tenant Admin only)

**Tests:** Zero cross-tenant leaks. Bandit clean. Rate limit returns 429. Restore drill verified.

---

## Task 20: Mobile UX Polish, Accessibility, and Pilot Launch

**Objective:** Every screen works on real smartphones; WCAG AA compliance; self-service onboarding; pilot support process in place.

**Backend:**
- Onboarding completion API; support request endpoint (rate-limited 3/hour)

**Frontend:**
- Real device testing (Android Chrome + iOS Safari); fix scroll, keyboard, touch target, camera issues
- Bottom-anchored CTAs on mobile for field-facing screens
- `axe-core` in CI (fail on critical/serious violations)
- Tenant onboarding wizard (4 steps; shown once; dismissal stored in settings)
- API error code → user-readable message mapping in `lib/api.ts`
- Context-sensitive help tooltips; "?" support slide-over

**Tests:** axe-core clean in CI. Onboarding wizard completes. Session expiry modal on mobile. All error codes mapped.

---

## Change Control

This plan is frozen. Any addition, removal, or material change to scope requires:
1. A written change request: requirement affected, business reason, expected benefit, urgency.
2. Impact assessment: schedule, architecture, security, data migration, test impact.
3. Approval by product owner and technical lead.
4. A new versioned plan document (v1.1, v2.0, etc.).

Bug fixes correcting non-compliance with existing requirements are not scope changes but must still be tracked.
