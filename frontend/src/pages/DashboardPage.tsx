import { useEffect, useState } from "react"

import { PageHeader } from "@/components/shared/PageHeader"
import { api } from "@/lib/api"

interface DashboardMetric {
  key: string
  label: string
  value: string | number
}

interface WarrantyAlert {
  id: string
  project_id: string
  project_name: string
  serial_number: string
  warranty_end_date: string
  status: "expired" | "expiring"
}

interface WarrantyAlerts {
  expired_count: number
  expiring_count: number
  alerts: WarrantyAlert[]
}

interface DashboardResponse {
  role: string
  metrics: DashboardMetric[]
  warranty_alerts: WarrantyAlerts
  lead_statuses?: Record<string, number>
  proposal_statuses?: Record<string, number>
  project_statuses?: Record<string, number>
  milestone_statuses?: Record<string, number>
  task_statuses?: Record<string, number>
  survey_statuses?: Record<string, number>
}

const statusSections: {
  key: keyof DashboardResponse
  title: string
}[] = [
  { key: "lead_statuses", title: "Lead Status" },
  { key: "proposal_statuses", title: "Proposal Status" },
  { key: "project_statuses", title: "Project Status" },
  { key: "milestone_statuses", title: "Milestone Status" },
  { key: "task_statuses", title: "Task Status" },
  { key: "survey_statuses", title: "Survey Status" },
]

const roleTitles: Record<string, string> = {
  tenant_admin: "Business Overview",
  sales: "Sales Dashboard",
  project_manager: "Project Dashboard",
  procurement: "Procurement Dashboard",
  survey_engineer: "My Survey Dashboard",
  design_engineer: "My Task Dashboard",
  technician: "My Task Dashboard",
  read_only: "Business Overview",
}

function formatRole(role: string): string {
  return role.replaceAll("_", " ")
}

export default function DashboardPage() {
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  useEffect(() => {
    let active = true

    async function loadDashboard() {
      try {
        const response = await api.get<DashboardResponse>("/api/v1/dashboard")

        if (active) {
          setDashboard(response.data)
          setError("")
        }
      } catch {
        if (active) {
          setError("Unable to load dashboard data. Please try again.")
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    void loadDashboard()

    return () => {
      active = false
    }
  }, [])

  if (loading) {
    return (
      <div className="space-y-4">
        <PageHeader title="Workspace" description="Loading your dashboard..." />
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {[1, 2, 3].map((item) => (
            <div
              key={item}
              className="h-28 animate-pulse rounded-lg border bg-card"
            />
          ))}
        </div>
      </div>
    )
  }

  if (error || !dashboard) {
    return (
      <div className="space-y-4">
        <PageHeader title="Workspace" description="Your Solar360 workspace." />
        <div role="alert" className="rounded-lg border border-destructive/40 p-4">
          <p className="text-sm text-destructive">
            {error || "Dashboard data is unavailable."}
          </p>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="mt-3 rounded-md border px-3 py-2 text-sm hover:bg-accent"
          >
            Retry
          </button>
        </div>
      </div>
    )
  }

  const sections = statusSections
    .map((section) => ({
      ...section,
      values: dashboard[section.key] as Record<string, number> | undefined,
    }))
    .filter((section) => section.values && Object.keys(section.values).length > 0)

  return (
    <div className="space-y-6">
      <PageHeader
        title={roleTitles[dashboard.role] ?? "Workspace"}
        description={`Live operational overview for ${formatRole(dashboard.role)}.`}
      />

      <section aria-label="Dashboard metrics">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {dashboard.metrics.map((metric) => (
            <article
              key={metric.key}
              className="rounded-lg border bg-card p-5 shadow-sm"
            >
              <p className="text-sm text-muted-foreground">{metric.label}</p>
              <p className="mt-2 text-2xl font-semibold tabular-nums">
                {metric.value}
              </p>
            </article>
          ))}
        </div>
      </section>

      <section aria-labelledby="warranty-alerts-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="warranty-alerts-heading" className="text-base font-semibold">
            Equipment Warranty Alerts
          </h2>
          <div className="flex gap-3 text-sm">
            <span className="text-destructive">
              {dashboard.warranty_alerts.expired_count} expired
            </span>
            <span className="text-amber-600">
              {dashboard.warranty_alerts.expiring_count} expiring soon
            </span>
          </div>
        </div>

        {dashboard.warranty_alerts.alerts.length === 0 ? (
          <div className="rounded-lg border border-green-600/30 bg-green-600/5 p-4 text-sm text-green-700">
            No expired or upcoming warranty expirations.
          </div>
        ) : (
          <div className="overflow-x-auto rounded-lg border">
            <table className="w-full text-left text-sm">
              <thead className="bg-muted/50">
                <tr>
                  <th className="px-4 py-3 font-medium">Serial Number</th>
                  <th className="px-4 py-3 font-medium">Project</th>
                  <th className="px-4 py-3 font-medium">Warranty End</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody>
                {dashboard.warranty_alerts.alerts.map((alert) => (
                  <tr key={alert.id} className="border-t">
                    <td className="px-4 py-3 font-medium">
                      {alert.serial_number}
                    </td>
                    <td className="px-4 py-3">{alert.project_name}</td>
                    <td className="px-4 py-3 tabular-nums">
                      {alert.warranty_end_date}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={
                          alert.status === "expired"
                            ? "font-medium text-destructive"
                            : "font-medium text-amber-600"
                        }
                      >
                        {alert.status === "expired" ? "Expired" : "Expiring soon"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {sections.map((section) => (
        <section key={section.key} className="space-y-3">
          <h2 className="text-base font-semibold">{section.title}</h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {Object.entries(section.values ?? {}).map(([status, count]) => (
              <div
                key={status}
                className="flex items-center justify-between rounded-lg border bg-card p-4"
              >
                <span className="text-sm text-muted-foreground">{status}</span>
                <span className="font-semibold tabular-nums">{count}</span>
              </div>
            ))}
          </div>
        </section>
      ))}
    </div>
  )
}
