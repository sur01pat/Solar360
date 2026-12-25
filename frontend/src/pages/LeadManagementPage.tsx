

import { useCallback, useEffect, useMemo, useState } from "react"
import axios from "axios"

import { api } from "@/lib/api"
import { PageHeader } from "@/components/shared/PageHeader"
import { CsvExportButton } from "@/components/shared/CsvExportButton"
import { DataTable } from "@/components/shared/DataTable"
import { StatusBadge } from "@/components/shared/StatusBadge"
import { EmptyState } from "@/components/shared/EmptyState"
import { ErrorBanner } from "@/components/shared/ErrorBanner"
import { SiteMapPicker } from "@/components/shared/SiteMapPicker"

type LeadStatus =
  | "New"
  | "Contacted"
  | "Qualified"
  | "Site Survey Scheduled"
  | "Proposal Sent"
  | "Won"
  | "Lost"

interface Lead {
  id: string
  reference: string
  customer_name: string
  email: string | null
  phone: string | null
  location: string
  customer_type: string
  lead_source: string
  requirement_summary: string
  status: LeadStatus
  owner_user_id: string
  follow_up_date: string | null
  created_at: string
  updated_at: string
  converted_customer_id: string | null
}

interface ConversionForm {
  customer_name: string
  email: string
  phone: string
  billing_address: string
  site_address: string
  latitude: number | null
  longitude: number | null
}

interface LeadOwner {
  id: string
  email: string
  role: string
  is_active: boolean
}

interface LeadActivity {
  id: string
  lead_id: string
  actor_user_id: string
  activity_type: string
  description: string
  created_at: string
}

interface DuplicateMatch {
  id: string
  reference: string
  customer_name: string
  email: string | null
  phone: string | null
  status: string
}

interface DuplicateResponse {
  has_duplicates: boolean
  matches: DuplicateMatch[]
}

const statuses: LeadStatus[] = [
  "New",
  "Contacted",
  "Qualified",
  "Site Survey Scheduled",
  "Proposal Sent",
  "Won",
  "Lost",
]

const nextStatus: Partial<Record<LeadStatus, LeadStatus[]>> = {
  New: ["Contacted"],
  Contacted: ["Qualified"],
  Qualified: ["Site Survey Scheduled"],
  "Site Survey Scheduled": ["Proposal Sent"],
  "Proposal Sent": ["Won", "Lost"],
}

interface LeadForm {
  customer_name: string
  email: string
  phone: string
  location: string
  customer_type: string
  lead_source: string
  requirement_summary: string
  owner_user_id: string
  follow_up_date: string
}

const emptyForm: LeadForm = {
  customer_name: "",
  email: "",
  phone: "",
  location: "",
  customer_type: "",
  lead_source: "",
  requirement_summary: "",
  owner_user_id: "",
  follow_up_date: "",
}

function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === "string") return detail
    if (detail) return JSON.stringify(detail)
    return error.message
  }
  return error instanceof Error ? error.message : "An unexpected error occurred."
}

function badgeStatus(status: LeadStatus): "success" | "warning" | "error" | "neutral" {
  if (status === "Won") return "success"
  if (status === "Lost") return "error"
  if (status === "Proposal Sent" || status === "Site Survey Scheduled") return "warning"
  return "neutral"
}

function formatDate(value: string | null): string {
  if (!value) return "—"
  return new Date(`${value.slice(0, 10)}T00:00:00`).toLocaleDateString()
}

function formatTimestamp(value: string): string {
  return new Date(value).toLocaleString()
}

export default function LeadManagementPage() {
  const [leads, setLeads] = useState<Lead[]>([])
  const [owners, setOwners] = useState<LeadOwner[]>([])
  const [selectedLead, setSelectedLead] = useState<Lead | null>(null)
  const [activities, setActivities] = useState<LeadActivity[]>([])

  const [loading, setLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [search, setSearch] = useState("")
  const [statusFilter, setStatusFilter] = useState("")
  const [ownerFilter, setOwnerFilter] = useState("")
  const [sourceFilter, setSourceFilter] = useState("")
  const [dateFrom, setDateFrom] = useState("")
  const [dateTo, setDateTo] = useState("")

  const [createOpen, setCreateOpen] = useState(false)
  const [form, setForm] = useState<LeadForm>(emptyForm)
  const [duplicates, setDuplicates] = useState<DuplicateMatch[]>([])
  const [duplicateChecking, setDuplicateChecking] = useState(false)
  const [note, setNote] = useState("")
  const [conversionOpen, setConversionOpen] = useState(false)
  const [conversionSaving, setConversionSaving] = useState(false)
  const [conversionError, setConversionError] = useState<string | null>(null)
  const [conversionForm, setConversionForm] = useState<ConversionForm>({
    customer_name: "",
    email: "",
    phone: "",
    billing_address: "",
    site_address: "",
    latitude: null,
    longitude: null,
  })


  const loadLeads = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const response = await api.get<Lead[]>("/api/v1/leads/", {
        params: {
          search: search || undefined,
          status: statusFilter || undefined,
          owner_user_id: ownerFilter || undefined,
          source: sourceFilter || undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
        },
      })
      setLeads(response.data)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setLoading(false)
    }
  }, [search, statusFilter, ownerFilter, sourceFilter, dateFrom, dateTo])

  const loadOwners = useCallback(async () => {
    try {
      const response = await api.get<LeadOwner[]>("/api/v1/leads/owners")
      setOwners(response.data)
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }, [])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadLeads()
    }, 0)
    return () => window.clearTimeout(timer)
  }, [loadLeads])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadOwners()
    }, 0)
    return () => window.clearTimeout(timer)
  }, [loadOwners])

  const sourceOptions = useMemo(
    () => [...new Set(leads.map((lead) => lead.lead_source))].sort(),
    [leads],
  )

  async function openLead(lead: Lead) {
    setSelectedLead(lead)
    setDetailLoading(true)
    setError(null)
    try {
      const [detail, activityResponse] = await Promise.all([
        api.get<Lead>(`/api/v1/leads/${lead.id}`),
        api.get<LeadActivity[]>(`/api/v1/leads/${lead.id}/activities`),
      ])
      setSelectedLead(detail.data)
      setActivities(activityResponse.data)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setDetailLoading(false)
    }
  }

  function closeCreate() {
    setCreateOpen(false)
    setForm(emptyForm)
    setDuplicates([])
  }

  useEffect(() => {
    if (!createOpen || (!form.email.trim() && !form.phone.trim())) {
      const clearTimer = window.setTimeout(() => setDuplicates([]), 0)
      return () => window.clearTimeout(clearTimer)
    }

    let cancelled = false
    const timer = window.setTimeout(async () => {
      setDuplicateChecking(true)
      try {
        const response = await api.get<DuplicateResponse>(
          "/api/v1/leads/duplicates",
          {
            params: {
              email: form.email.trim() || undefined,
              phone: form.phone.trim() || undefined,
            },
          },
        )
        if (!cancelled) setDuplicates(response.data.matches)
      } catch {
        if (!cancelled) setDuplicates([])
      } finally {
        if (!cancelled) setDuplicateChecking(false)
      }
    }, 500)

    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [createOpen, form.email, form.phone])

  async function createLead(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      await api.post<Lead>("/api/v1/leads/", {
        customer_name: form.customer_name.trim(),
        email: form.email.trim() || null,
        phone: form.phone.trim() || null,
        location: form.location.trim(),
        customer_type: form.customer_type,
        lead_source: form.lead_source.trim(),
        requirement_summary: form.requirement_summary.trim(),
        owner_user_id: form.owner_user_id || null,
        follow_up_date: form.follow_up_date || null,
      })
      closeCreate()
      await loadLeads()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function changeStatus(status: LeadStatus) {
    if (!selectedLead) return
    setSaving(true)
    setError(null)
    try {
      const response = await api.patch<Lead>(
        `/api/v1/leads/${selectedLead.id}/status`,
        { status },
      )
      setSelectedLead(response.data)
      await refreshActivities(response.data.id)
      await loadLeads()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function changeOwner(ownerUserId: string) {
    if (!selectedLead || !ownerUserId) return
    setSaving(true)
    setError(null)
    try {
      const response = await api.patch<Lead>(
        `/api/v1/leads/${selectedLead.id}/owner`,
        { owner_user_id: ownerUserId },
      )
      setSelectedLead(response.data)
      await refreshActivities(response.data.id)
      await loadLeads()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function changeFollowUp(value: string) {
    if (!selectedLead) return
    setSaving(true)
    setError(null)
    try {
      const response = await api.patch<Lead>(
        `/api/v1/leads/${selectedLead.id}/follow-up`,
        { follow_up_date: value || null },
      )
      setSelectedLead(response.data)
      await refreshActivities(response.data.id)
      await loadLeads()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function refreshActivities(leadId: string) {
    const response = await api.get<LeadActivity[]>(
      `/api/v1/leads/${leadId}/activities`,
    )
    setActivities(response.data)
  }

  async function addNote(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selectedLead || !note.trim()) return
    setSaving(true)
    setError(null)
    try {
      await api.post(`/api/v1/leads/${selectedLead.id}/notes`, {
        description: note.trim(),
      })
      setNote("")
      await refreshActivities(selectedLead.id)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  function openConversion() {
    if (!selectedLead) return

    setConversionForm({
      customer_name: selectedLead.customer_name,
      email: selectedLead.email || "",
      phone: selectedLead.phone || "",
      billing_address: "",
      site_address: selectedLead.location,
      latitude: null,
      longitude: null,
    })
    setConversionError(null)
    setConversionOpen(true)
  }

  async function convertLead(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selectedLead) return

    setConversionSaving(true)
    setConversionError(null)

    try {
      const response = await api.post<{
        customer: { id: string }
      }>(`/api/v1/leads/${selectedLead.id}/convert`, {
        customer_name: conversionForm.customer_name.trim(),
        email: conversionForm.email.trim() || null,
        phone: conversionForm.phone.trim() || null,
        billing_address: conversionForm.billing_address.trim() || null,
        site_address: conversionForm.site_address.trim(),
        latitude: conversionForm.latitude,
        longitude: conversionForm.longitude,
      })

      setSelectedLead({
        ...selectedLead,
        converted_customer_id: response.data.customer.id,
      })
      setConversionOpen(false)
      await loadLeads()
    } catch (cause) {
      setConversionError(errorMessage(cause))
    } finally {
      setConversionSaving(false)
    }
  }

  const columns = [
    { key: "reference", label: "Lead Reference" },
    { key: "customer", label: "Customer" },
    { key: "contact", label: "Contact" },
    { key: "source", label: "Source" },
    { key: "owner", label: "Owner" },
    { key: "status", label: "Status" },
    { key: "follow_up", label: "Follow-up" },
  ]

  const rows = leads.map((lead) => ({
    id: lead.id,
    reference: (
      <button
        type="button"
        onClick={() => void openLead(lead)}
        className="font-medium text-primary hover:underline"
      >
        {lead.reference}
      </button>
    ),
    customer: (
      <button
        type="button"
        onClick={() => void openLead(lead)}
        className="text-left hover:underline"
      >
        {lead.customer_name}
      </button>
    ),
    contact: (
      <span>
        {lead.email || "—"}
        {lead.phone && <span className="block text-xs text-muted-foreground">{lead.phone}</span>}
      </span>
    ),
    source: lead.lead_source,
    owner: owners.find((owner) => owner.id === lead.owner_user_id)?.email ?? "—",
    status: <StatusBadge status={badgeStatus(lead.status)} label={lead.status} />,
    follow_up: formatDate(lead.follow_up_date),
  }))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Lead Management"
        description="Capture, track and manage sales leads through the pipeline."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <CsvExportButton
              resource="leads"
              params={{
                search: search || undefined,
                status: statusFilter || undefined,
                owner_user_id: ownerFilter || undefined,
                source: sourceFilter || undefined,
                date_from: dateFrom || undefined,
                date_to: dateTo || undefined,
              }}
            />
            <button
              type="button"
              onClick={() => setCreateOpen(true)}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90"
          >
            New Lead
          </button>
                  </div>
        }
      />

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      <section className="space-y-4">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setStatusFilter("")}
            aria-pressed={!statusFilter}
            className={`rounded-full border px-3 py-1.5 text-sm ${!statusFilter ? "bg-primary text-primary-foreground" : "hover:bg-accent"}`}
          >
            All
          </button>
          {statuses.map((status) => (
            <button
              key={status}
              type="button"
              onClick={() => setStatusFilter(statusFilter === status ? "" : status)}
              aria-pressed={statusFilter === status}
              className={`rounded-full border px-3 py-1.5 text-sm ${statusFilter === status ? "bg-primary text-primary-foreground" : "hover:bg-accent"}`}
            >
              {status}
            </button>
          ))}
        </div>

        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-5">
          <input
            aria-label="Search leads"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search customer, email or phone"
            className="rounded-md border bg-background px-3 py-2 text-sm"
          />
          <select
            aria-label="Filter by owner"
            value={ownerFilter}
            onChange={(event) => setOwnerFilter(event.target.value)}
            className="rounded-md border bg-background px-3 py-2 text-sm"
          >
            <option value="">All owners</option>
            {owners.map((owner) => (
              <option key={owner.id} value={owner.id}>{owner.email}</option>
            ))}
          </select>
          <select
            aria-label="Filter by source"
            value={sourceFilter}
            onChange={(event) => setSourceFilter(event.target.value)}
            className="rounded-md border bg-background px-3 py-2 text-sm"
          >
            <option value="">All sources</option>
            {sourceOptions.map((source) => (
              <option key={source} value={source}>{source}</option>
            ))}
          </select>
          <input
            aria-label="Created from date"
            type="date"
            value={dateFrom}
            onChange={(event) => setDateFrom(event.target.value)}
            className="rounded-md border bg-background px-3 py-2 text-sm"
          />
          <input
            aria-label="Created to date"
            type="date"
            value={dateTo}
            onChange={(event) => setDateTo(event.target.value)}
            className="rounded-md border bg-background px-3 py-2 text-sm"
          />
        </div>

        {loading ? (
          <p className="py-8 text-sm text-muted-foreground">Loading leads...</p>
        ) : leads.length === 0 ? (
          <EmptyState
            title="No leads found"
            description="Create a lead or adjust the filters to see matching records."
            action={
              <button
                type="button"
                onClick={() => setCreateOpen(true)}
                className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground"
              >
                New Lead
              </button>
            }
          />
        ) : (
          <DataTable columns={columns} rows={rows} rowKey="id" />
        )}
      </section>

      {createOpen && (
        <div className="fixed inset-0 z-40 flex justify-end bg-slate-950/35">
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="new-lead-title"
            className="h-full w-full max-w-xl overflow-y-auto border-l border-slate-200 bg-white p-6 text-slate-900 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <h2 id="new-lead-title" className="text-xl font-semibold">New Lead</h2>
              <button type="button" onClick={closeCreate} aria-label="Close" className="rounded-md border px-3 py-1">✕</button>
            </div>

            <form onSubmit={(event) => void createLead(event)} className="mt-6 space-y-4">
              <div>
                <label className="mb-1 block text-sm font-medium" htmlFor="lead-customer">Customer name *</label>
                <input id="lead-customer" required maxLength={255} value={form.customer_name} onChange={(event) => setForm({ ...form, customer_name: event.target.value })} className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-sm font-medium" htmlFor="lead-email">Email</label>
                  <input id="lead-email" type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-sm font-medium" htmlFor="lead-phone">Phone</label>
                  <input id="lead-phone" value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
                </div>
              </div>

              {duplicateChecking && <p className="text-xs text-muted-foreground">Checking for possible duplicates...</p>}
              {duplicates.length > 0 && (
                <div role="alert" className="rounded-md border border-amber-400 bg-amber-50 p-3 text-sm text-amber-950">
                  <p className="font-semibold">Possible duplicate leads found</p>
                  <p className="mt-1">Review these matches before continuing. You can still create this lead.</p>
                  <ul className="mt-2 list-disc space-y-1 pl-5">
                    {duplicates.map((match) => (
                      <li key={match.id}>
                        {match.reference} — {match.customer_name} ({match.status})
                        {match.email && ` · ${match.email}`}
                        {match.phone && ` · ${match.phone}`}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div>
                <label className="mb-1 block text-sm font-medium" htmlFor="lead-location">Location *</label>
                <input id="lead-location" required value={form.location} onChange={(event) => setForm({ ...form, location: event.target.value })} className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-sm font-medium" htmlFor="lead-type">Customer type *</label>
                  <input id="lead-type" required value={form.customer_type} onChange={(event) => setForm({ ...form, customer_type: event.target.value })} className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-sm font-medium" htmlFor="lead-source">Lead source *</label>
                  <input id="lead-source" required value={form.lead_source} onChange={(event) => setForm({ ...form, lead_source: event.target.value })} className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-sm font-medium" htmlFor="lead-requirement">Requirement summary *</label>
                <textarea id="lead-requirement" required rows={4} value={form.requirement_summary} onChange={(event) => setForm({ ...form, requirement_summary: event.target.value })} className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-sm font-medium" htmlFor="lead-owner">Lead owner</label>
                  <select id="lead-owner" value={form.owner_user_id} onChange={(event) => setForm({ ...form, owner_user_id: event.target.value })} className="w-full rounded-md border bg-background px-3 py-2 text-sm">
                    <option value="">Assign to me</option>
                    {owners.map((owner) => <option key={owner.id} value={owner.id}>{owner.email}</option>)}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-sm font-medium" htmlFor="lead-follow-up">Follow-up date</label>
                  <input id="lead-follow-up" type="date" value={form.follow_up_date} onChange={(event) => setForm({ ...form, follow_up_date: event.target.value })} className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
                </div>
              </div>

              <div className="flex justify-end gap-3 border-t pt-4">
                <button type="button" onClick={closeCreate} disabled={saving} className="rounded-md border px-4 py-2 text-sm">Cancel</button>
                <button type="submit" disabled={saving} className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50">
                  {saving ? "Creating..." : "Create Lead"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}

      {selectedLead && (
        <div className="fixed inset-0 z-40 overflow-y-auto bg-black/50 p-4">
          <section className="mx-auto my-4 max-w-6xl rounded-xl bg-background p-6 shadow-xl">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-sm text-muted-foreground">{selectedLead.reference}</p>
                <h2 className="text-2xl font-semibold">{selectedLead.customer_name}</h2>
                <div className="mt-2">
                  <StatusBadge status={badgeStatus(selectedLead.status)} label={selectedLead.status} />
                </div>
              </div>
              <div className="flex gap-2">
                {selectedLead.converted_customer_id ? (
                  <span className="rounded-md border px-3 py-2 text-sm text-muted-foreground">
                    Already converted
                  </span>
                ) : ["Qualified", "Won"].includes(selectedLead.status) ? (
                  <button
                    type="button"
                    onClick={openConversion}
                    className="rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground"
                  >
                    Convert to Customer
                  </button>
                ) : null}
                <button type="button" onClick={() => setSelectedLead(null)} className="rounded-md border px-3 py-2 text-sm">Close</button>
              </div>
            </div>

            {detailLoading ? (
              <p className="py-10 text-sm text-muted-foreground">Loading lead details...</p>
            ) : (
              <div className="mt-6 grid gap-6 lg:grid-cols-2">
                <div className="space-y-5">
                  <section className="space-y-3 rounded-lg border p-4">
                    <h3 className="font-semibold">Lead information</h3>
                    <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
                      <div><dt className="text-muted-foreground">Email</dt><dd>{selectedLead.email || "—"}</dd></div>
                      <div><dt className="text-muted-foreground">Phone</dt><dd>{selectedLead.phone || "—"}</dd></div>
                      <div><dt className="text-muted-foreground">Location</dt><dd>{selectedLead.location}</dd></div>
                      <div><dt className="text-muted-foreground">Customer type</dt><dd>{selectedLead.customer_type}</dd></div>
                      <div><dt className="text-muted-foreground">Lead source</dt><dd>{selectedLead.lead_source}</dd></div>
                      <div><dt className="text-muted-foreground">Created</dt><dd>{formatTimestamp(selectedLead.created_at)}</dd></div>
                    </dl>
                    <div>
                      <p className="text-sm text-muted-foreground">Requirement summary</p>
                      <p className="mt-1 whitespace-pre-wrap text-sm">{selectedLead.requirement_summary}</p>
                    </div>
                  </section>

                  <section className="space-y-3 rounded-lg border p-4">
                    <h3 className="font-semibold">Pipeline status</h3>
                    <ol className="space-y-2">
                      {statuses.map((status, index) => {
                        const reached = statuses.indexOf(selectedLead.status)
                        const isCurrent = selectedLead.status === status
                        const isLost = selectedLead.status === "Lost" && status === "Lost"
                        return (
                          <li key={status} className={`flex items-center gap-3 text-sm ${isCurrent ? "font-semibold text-primary" : reached > index ? "text-muted-foreground" : "text-muted-foreground"}`}>
                            <span className={`flex size-6 items-center justify-center rounded-full border text-xs ${isCurrent ? "border-primary bg-primary text-primary-foreground" : reached > index ? "border-green-600 bg-green-50 text-green-700" : "border-muted"}`}>
                              {reached > index ? "✓" : index + 1}
                            </span>
                            {status}
                            {isLost && <span className="text-xs">(closed)</span>}
                          </li>
                        )
                      })}
                    </ol>
                    {nextStatus[selectedLead.status] && (
                      <div className="flex flex-wrap gap-2 border-t pt-3">
                        {nextStatus[selectedLead.status]?.map((status) => (
                          <button key={status} type="button" disabled={saving} onClick={() => void changeStatus(status)} className="rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground disabled:opacity-50">
                            Move to {status}
                          </button>
                        ))}
                      </div>
                    )}
                    {!nextStatus[selectedLead.status] && <p className="border-t pt-3 text-sm text-muted-foreground">This lead is closed. No further status transitions are available.</p>}
                  </section>

                  <section className="space-y-3 rounded-lg border p-4">
                    <h3 className="font-semibold">Assignment and follow-up</h3>
                    <div>
                      <label htmlFor="detail-owner" className="mb-1 block text-sm text-muted-foreground">Lead owner</label>
                      <select id="detail-owner" disabled={saving} value={selectedLead.owner_user_id} onChange={(event) => void changeOwner(event.target.value)} className="w-full rounded-md border bg-background px-3 py-2 text-sm">
                        {owners.map((owner) => <option key={owner.id} value={owner.id}>{owner.email}</option>)}
                      </select>
                    </div>
                    <div>
                      <label htmlFor="detail-follow-up" className="mb-1 block text-sm text-muted-foreground">Follow-up date</label>
                      <input id="detail-follow-up" type="date" disabled={saving} value={selectedLead.follow_up_date || ""} onChange={(event) => void changeFollowUp(event.target.value)} className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
                    </div>
                  </section>
                </div>

                <div className="space-y-5">
                  <section className="space-y-3 rounded-lg border p-4">
                    <h3 className="font-semibold">Activity timeline</h3>
                    {activities.length === 0 ? (
                      <p className="text-sm text-muted-foreground">No activity recorded.</p>
                    ) : (
                      <ol className="space-y-4">
                        {activities.map((activity) => (
                          <li key={activity.id} className="border-l-2 border-muted pl-4">
                            <p className="text-sm">{activity.description}</p>
                            <p className="mt-1 text-xs text-muted-foreground">
                              {activity.activity_type.replaceAll("_", " ")} · {formatTimestamp(activity.created_at)}
                            </p>
                          </li>
                        ))}
                      </ol>
                    )}
                  </section>

                  <section className="space-y-3 rounded-lg border p-4">
                    <h3 className="font-semibold">Add note</h3>
                    <form onSubmit={(event) => void addNote(event)} className="space-y-3">
                      <textarea
                        aria-label="Lead note"
                        required
                        rows={4}
                        value={note}
                        onChange={(event) => setNote(event.target.value)}
                        placeholder="Record a note or interaction..."
                        className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                      />
                      <div className="flex justify-end">
                        <button type="submit" disabled={saving || !note.trim()} className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50">
                          {saving ? "Saving..." : "Add note"}
                        </button>
                      </div>
                    </form>
                  </section>
                </div>
              </div>
            )}
          </section>

          {conversionOpen && (
            <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-950/50 p-4">
              <section
                role="dialog"
                aria-modal="true"
                aria-labelledby="conversion-title"
                className="mx-auto my-4 max-w-6xl rounded-xl border bg-white p-6 text-slate-900 shadow-2xl"
              >
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <h2 id="conversion-title" className="text-xl font-semibold">
                      Convert Lead to Customer
                    </h2>
                    <p className="mt-1 text-sm text-slate-500">
                      Review the lead and confirm customer and site details.
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={conversionSaving}
                    onClick={() => setConversionOpen(false)}
                    className="rounded-md border px-3 py-2 text-sm"
                  >
                    Close
                  </button>
                </div>

                {conversionError && (
                  <div role="alert" className="mt-4 rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-800">
                    {conversionError}
                  </div>
                )}

                <form onSubmit={(event) => void convertLead(event)} className="mt-6">
                  <div className="grid gap-6 lg:grid-cols-2">
                    <section className="space-y-4 rounded-lg border p-4">
                      <h3 className="font-semibold">Lead preview</h3>
                      <dl className="space-y-3 text-sm">
                        <div>
                          <dt className="text-slate-500">Lead reference</dt>
                          <dd className="font-medium">{selectedLead.reference}</dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Customer name</dt>
                          <dd>{selectedLead.customer_name}</dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Email</dt>
                          <dd>{selectedLead.email || "—"}</dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Phone</dt>
                          <dd>{selectedLead.phone || "—"}</dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Lead location</dt>
                          <dd className="whitespace-pre-wrap">{selectedLead.location}</dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Requirement summary</dt>
                          <dd className="whitespace-pre-wrap">{selectedLead.requirement_summary}</dd>
                        </div>
                      </dl>
                    </section>

                    <section className="space-y-4 rounded-lg border p-4">
                      <h3 className="font-semibold">Customer and site details</h3>

                      <div>
                        <label htmlFor="conversion-name" className="mb-1 block text-sm font-medium">
                          Customer name *
                        </label>
                        <input
                          id="conversion-name"
                          required
                          maxLength={255}
                          value={conversionForm.customer_name}
                          onChange={(event) => setConversionForm({ ...conversionForm, customer_name: event.target.value })}
                          className="w-full rounded-md border px-3 py-2 text-sm"
                        />
                      </div>

                      <div className="grid gap-3 sm:grid-cols-2">
                        <div>
                          <label htmlFor="conversion-email" className="mb-1 block text-sm font-medium">Email</label>
                          <input
                            id="conversion-email"
                            type="email"
                            value={conversionForm.email}
                            onChange={(event) => setConversionForm({ ...conversionForm, email: event.target.value })}
                            className="w-full rounded-md border px-3 py-2 text-sm"
                          />
                        </div>
                        <div>
                          <label htmlFor="conversion-phone" className="mb-1 block text-sm font-medium">Phone</label>
                          <input
                            id="conversion-phone"
                            value={conversionForm.phone}
                            onChange={(event) => setConversionForm({ ...conversionForm, phone: event.target.value })}
                            className="w-full rounded-md border px-3 py-2 text-sm"
                          />
                        </div>
                      </div>

                      <div>
                        <label htmlFor="conversion-billing" className="mb-1 block text-sm font-medium">
                          Billing address
                        </label>
                        <textarea
                          id="conversion-billing"
                          rows={2}
                          value={conversionForm.billing_address}
                          onChange={(event) => setConversionForm({ ...conversionForm, billing_address: event.target.value })}
                          className="w-full rounded-md border px-3 py-2 text-sm"
                        />
                      </div>

                      <div>
                        <label htmlFor="conversion-site" className="mb-1 block text-sm font-medium">
                          Site address *
                        </label>
                        <textarea
                          id="conversion-site"
                          required
                          rows={2}
                          value={conversionForm.site_address}
                          onChange={(event) => setConversionForm({ ...conversionForm, site_address: event.target.value })}
                          className="w-full rounded-md border px-3 py-2 text-sm"
                        />
                      </div>

                      <div>
                        <p className="mb-2 text-sm font-medium">Site location pin</p>
                        <SiteMapPicker
                          latitude={conversionForm.latitude}
                          longitude={conversionForm.longitude}
                          onChange={(latitude, longitude) => {
                            setConversionForm({ ...conversionForm, latitude, longitude })
                          }}
                        />
                      </div>
                    </section>
                  </div>

                  <div className="mt-6 flex justify-end gap-3 border-t pt-4">
                    <button
                      type="button"
                      disabled={conversionSaving}
                      onClick={() => setConversionOpen(false)}
                      className="rounded-md border px-4 py-2 text-sm"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      disabled={conversionSaving}
                      className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
                    >
                      {conversionSaving ? "Converting..." : "Confirm Conversion"}
                    </button>
                  </div>
                </form>
              </section>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

