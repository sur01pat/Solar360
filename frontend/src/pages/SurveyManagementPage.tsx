import { useCallback, useEffect, useState } from "react"
import { isAxiosError } from "axios"
import { useNavigate } from "react-router-dom"

import { api } from "@/lib/api"
import { useAuth } from "@/contexts/useAuth"
import { PageHeader } from "@/components/shared/PageHeader"
import { CsvExportButton } from "@/components/shared/CsvExportButton"
import { DataTable } from "@/components/shared/DataTable"
import { EmptyState } from "@/components/shared/EmptyState"
import { ErrorBanner } from "@/components/shared/ErrorBanner"
import { StatusBadge } from "@/components/shared/StatusBadge"

interface Survey {
  id: string
  site_id: string
  customer_name: string
  site_address: string
  assigned_engineer_id: string
  scheduled_at: string | null
  status: string
}

interface SiteOption {
  id: string
  customer_name: string
  address: string
}

interface EngineerOption {
  id: string
  email: string
}

function getErrorMessage(error: unknown): string {
  if (isAxiosError(error)) {
    return error.response?.data?.detail ?? error.message
  }
  return "An unexpected error occurred."
}

function getStatusVariant(
  status: string,
): "success" | "warning" | "error" | "neutral" {
  switch (status) {
    case "Approved":
      return "success"
    case "Returned for Clarification":
      return "error"
    case "Draft":
    case "Submitted":
      return "warning"
    default:
      return "neutral"
  }
}

export default function SurveyManagementPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const canSchedule = ["tenant_admin", "project_manager"].includes(
    user?.role ?? "",
  )

  const [surveys, setSurveys] = useState<Survey[]>([])
  const [sites, setSites] = useState<SiteOption[]>([])
  const [engineers, setEngineers] = useState<EngineerOption[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [showScheduleForm, setShowScheduleForm] = useState(false)
  const [saving, setSaving] = useState(false)

  const [siteId, setSiteId] = useState("")
  const [engineerId, setEngineerId] = useState("")
  const [scheduledAt, setScheduledAt] = useState("")

  const loadSurveys = useCallback(async () => {
    try {
      setError("")
      const response = await api.get<Survey[]>("/api/v1/surveys/")
      setSurveys(response.data)
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [])

  const loadSchedulingOptions = useCallback(async () => {
    if (!canSchedule) return

    try {
      const [siteResponse, engineerResponse] = await Promise.all([
        api.get<SiteOption[]>("/api/v1/surveys/lookup/sites"),
        api.get<EngineerOption[]>("/api/v1/surveys/lookup/engineers"),
      ])
      setSites(siteResponse.data)
      setEngineers(engineerResponse.data)
    } catch (err) {
      setError(getErrorMessage(err))
    }
  }, [canSchedule])

  useEffect(() => {
    void loadSurveys()
    void loadSchedulingOptions()
  }, [loadSurveys, loadSchedulingOptions])

  async function handleSchedule(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!siteId || !engineerId) {
      setError("Select a site and a Survey Engineer.")
      return
    }

    setSaving(true)
    setError("")

    try {
      await api.post("/api/v1/surveys/", {
        site_id: siteId,
        assigned_engineer_id: engineerId,
        scheduled_at: scheduledAt
          ? new Date(scheduledAt).toISOString()
          : null,
      })

      setShowScheduleForm(false)
      setSiteId("")
      setEngineerId("")
      setScheduledAt("")
      await loadSurveys()
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const engineerName = (id: string) => {
    if (id === user?.id) return "You"
    return engineers.find((engineer) => engineer.id === id)?.email ?? "—"
  }

  const columns = [
    { key: "customer", label: "Customer" },
    { key: "site", label: "Site" },
    { key: "engineer", label: "Survey Engineer" },
    { key: "scheduled", label: "Scheduled" },
    { key: "status", label: "Status" },
    { key: "action", label: "Action" },
  ]

  const rows = surveys.map((survey) => ({
    id: survey.id,
    customer: survey.customer_name,
    site: survey.site_address,
    engineer: engineerName(survey.assigned_engineer_id),
    scheduled: survey.scheduled_at
      ? new Date(survey.scheduled_at).toLocaleString()
      : "Not scheduled",
    status: (
      <StatusBadge
        status={getStatusVariant(survey.status)}
        label={survey.status}
      />
    ),
    action: (
      <button
        type="button"
        onClick={() => navigate(`/app/surveys/${survey.id}`)}
        className="rounded-md border px-3 py-1.5 text-sm font-medium hover:bg-muted"
      >
        Open Survey
      </button>
    ),
  }))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Site Surveys"
        description="Schedule and manage GPS-based site surveys."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <CsvExportButton resource="surveys" />
            {canSchedule ? (
              <button
              type="button"
              onClick={() => setShowScheduleForm(true)}
              className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90"
            >
              Schedule Survey
            </button>
          ) : undefined
                    }
          </div>
        }
      />

      {error && <ErrorBanner message={error} />}

      {showScheduleForm && canSchedule && (
        <section className="rounded-lg border bg-card p-4">
          <h2 className="mb-4 text-lg font-semibold">Schedule a Survey</h2>

          <form onSubmit={handleSchedule} className="grid gap-4 md:grid-cols-2">
            <label className="space-y-1 text-sm">
              <span className="font-medium">Customer Site</span>
              <select
                required
                value={siteId}
                onChange={(event) => setSiteId(event.target.value)}
                className="w-full rounded-md border bg-background px-3 py-2"
              >
                <option value="">Select a site</option>
                {sites.map((site) => (
                  <option key={site.id} value={site.id}>
                    {site.customer_name} — {site.address}
                  </option>
                ))}
              </select>
            </label>

            <label className="space-y-1 text-sm">
              <span className="font-medium">Survey Engineer</span>
              <select
                required
                value={engineerId}
                onChange={(event) => setEngineerId(event.target.value)}
                className="w-full rounded-md border bg-background px-3 py-2"
              >
                <option value="">Select an engineer</option>
                {engineers.map((engineer) => (
                  <option key={engineer.id} value={engineer.id}>
                    {engineer.email}
                  </option>
                ))}
              </select>
            </label>

            <label className="space-y-1 text-sm md:col-span-2">
              <span className="font-medium">Scheduled Date and Time (optional)</span>
              <input
                type="datetime-local"
                value={scheduledAt}
                onChange={(event) => setScheduledAt(event.target.value)}
                className="w-full rounded-md border bg-background px-3 py-2 md:max-w-sm"
              />
            </label>

            <div className="flex gap-2 md:col-span-2">
              <button
                type="submit"
                disabled={saving}
                className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
              >
                {saving ? "Scheduling..." : "Schedule"}
              </button>
              <button
                type="button"
                onClick={() => setShowScheduleForm(false)}
                disabled={saving}
                className="rounded-md border px-4 py-2 text-sm font-medium"
              >
                Cancel
              </button>
            </div>
          </form>
        </section>
      )}

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading surveys...</p>
      ) : surveys.length === 0 ? (
        <EmptyState
          title="No surveys found"
          description={
            canSchedule
              ? "Schedule a survey to get started."
              : "No surveys have been assigned to you yet."
          }
        />
      ) : (
        <DataTable columns={columns} rows={rows} rowKey="id" />
      )}
    </div>
  )
}
