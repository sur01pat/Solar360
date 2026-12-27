import { useCallback, useEffect, useState } from "react"
import { Link, useNavigate, useParams } from "react-router-dom"
import axios from "axios"

import { api } from "@/lib/api"
import { PageHeader } from "@/components/shared/PageHeader"
import { CsvExportButton } from "@/components/shared/CsvExportButton"
import { DataTable } from "@/components/shared/DataTable"
import { EmptyState } from "@/components/shared/EmptyState"
import { ErrorBanner } from "@/components/shared/ErrorBanner"

interface Project {
  id: string
  customer_id: string
  project_manager_id: string | null
  project_number: string
  name: string
  description: string | null
  status: string
  start_date: string | null
  target_completion_date: string | null
  actual_completion_date: string | null
  created_at: string
  updated_at: string
  percent_complete: number
}

interface Task {
  id: string
  milestone_id: string
  title: string
  description: string | null
  assigned_to_user_id: string | null
  status: string
  due_date: string | null
  completed_at: string | null
}

interface Milestone {
  id: string
  name: string
  description: string | null
  sequence: number
  is_mandatory: boolean
  status: string
  due_date: string | null
  completed_at: string | null
  tasks: Task[]
}

interface ProjectDetail extends Project {
  milestones: Milestone[]
}

interface EquipmentAsset {
  id: string
  project_id: string
  serial_number: string
  installation_date: string | null
  warranty_start_date: string | null
  warranty_end_date: string | null
  status: string
  notes: string | null
  created_at: string
  updated_at: string
}

interface Customer {
  id: string
  name: string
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

function dateLabel(value: string | null) {
  return value ? new Date(value).toLocaleDateString() : "—"
}

export default function ProjectManagementPage() {
  const navigate = useNavigate()
  const { projectId } = useParams()
  const [projects, setProjects] = useState<Project[]>([])
  const [project, setProject] = useState<ProjectDetail | null>(null)
  const [assets, setAssets] = useState<EquipmentAsset[]>([])
  const [assetsLoading, setAssetsLoading] = useState(false)
  const [assetModalOpen, setAssetModalOpen] = useState(false)
  const [activeProjectTab, setActiveProjectTab] = useState<"overview" | "assets" | "milestones">("overview")
  const [assetBulkText, setAssetBulkText] = useState("")
  const [assetsSaving, setAssetsSaving] = useState(false)
  const [customers, setCustomers] = useState<Customer[]>([])
  const [templates, setTemplates] = useState<Record<string, unknown>>({})
  const [search, setSearch] = useState("")
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [customerId, setCustomerId] = useState("")
  const [projectNumber, setProjectNumber] = useState("")
  const [name, setName] = useState("")
  const [description, setDescription] = useState("")
  const [startDate, setStartDate] = useState("")
  const [targetDate, setTargetDate] = useState("")
  const [template, setTemplate] = useState("")

  const loadProjects = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const response = await api.get<Project[]>("/api/v1/projects", {
        params: search.trim() ? { search: search.trim() } : {},
      })
      setProjects(response.data)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setLoading(false)
    }
  }, [search])

  const loadDetail = useCallback(async () => {
    if (!projectId) return
    setLoading(true)
    setError(null)
    try {
      const response = await api.get<ProjectDetail>(`/api/v1/projects/${projectId}`)
      setProject(response.data)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setLoading(false)
    }
  }, [projectId])

  const loadAssets = useCallback(async () => {
    if (!projectId) return
    setAssetsLoading(true)
    try {
      const response = await api.get<EquipmentAsset[]>(
        `/api/v1/projects/${projectId}/assets`,
      )
      setAssets(response.data)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setAssetsLoading(false)
    }
  }, [projectId])

  useEffect(() => {
    if (projectId) {
      void loadDetail()
      void loadAssets()
    } else {
      void loadProjects()
      setAssets([])
    }
  }, [projectId, loadDetail, loadAssets, loadProjects])

  useEffect(() => {
    if (!formOpen) return
    let active = true
    Promise.all([
      api.get<Customer[]>("/api/v1/customers/"),
      api.get<Record<string, unknown>>("/api/v1/projects/templates"),
    ])
      .then(([customerResponse, templateResponse]) => {
        if (!active) return
        setCustomers(customerResponse.data)
        setTemplates(templateResponse.data)
      })
      .catch((cause) => {
        if (active) setError(errorMessage(cause))
      })
    return () => {
      active = false
    }
  }, [formOpen])

  async function createProject(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!customerId || !projectNumber.trim() || !name.trim()) return
    setSaving(true)
    setError(null)
    try {
      const response = await api.post<Project>("/api/v1/projects", {
        customer_id: customerId,
        project_number: projectNumber.trim(),
        name: name.trim(),
        description: description.trim() || null,
        start_date: startDate || null,
        target_completion_date: targetDate || null,
        milestone_template: template || null,
      })
      setFormOpen(false)
      navigate(`/app/projects/${response.data.id}`)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function submitBulkAssets(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!projectId || !assetBulkText.trim()) return

    const assetsPayload = assetBulkText
      .split(/\\r?\\n/)
      .map((line) => line.trim())
      .filter(Boolean)
      .map((line) => {
        const [serial_number, installation_date, warranty_start_date,
          warranty_end_date, notes] = line.split("\\t").map((value) => value.trim())

        return {
          serial_number,
          installation_date: installation_date || null,
          warranty_start_date: warranty_start_date || null,
          warranty_end_date: warranty_end_date || null,
          notes: notes || null,
        }
      })

    if (assetsPayload.some((asset) => !asset.serial_number)) {
      setError("Every row must include a serial number.")
      return
    }

    setAssetsSaving(true)
    setError(null)
    try {
      await api.post(
        `/api/v1/projects/${projectId}/assets/bulk`,
        { assets: assetsPayload },
      )
      setAssetModalOpen(false)
      setAssetBulkText("")
      await loadAssets()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setAssetsSaving(false)
    }
  }

  async function updateMilestone(milestone: Milestone, status: string) {
    if (!project) return
    setError(null)
    try {
      await api.patch(
        `/api/v1/projects/${project.id}/milestones/${milestone.id}`,
        { status },
      )
      await loadDetail()
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }

  async function updateTask(task: Task, status: string) {
    if (!project) return
    setError(null)
    try {
      await api.patch(
        `/api/v1/projects/${project.id}/tasks/${task.id}`,
        { status },
      )
      await loadDetail()
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }

  async function addTask(milestone: Milestone) {
    if (!project) return
    const title = window.prompt("Enter task title")
    if (!title?.trim()) return
    setError(null)
    try {
      await api.post(
        `/api/v1/projects/${project.id}/milestones/${milestone.id}/tasks`,
        { title: title.trim() },
      )
      await loadDetail()
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }

  if (projectId) {
    return (
      <div className="space-y-6">
        <div>
          <Link to="/app/projects" className="text-sm text-primary hover:underline">
            ← All projects
          </Link>
        </div>
        {error && <ErrorBanner message={error} />}
        {loading ? (
          <p className="py-8 text-sm text-muted-foreground">Loading project...</p>
        ) : project ? (
          <>
            <PageHeader
              title={project.name}
              description={`${project.project_number} · ${project.status}`}
            />
            <div className="flex flex-wrap gap-2 border-b" role="tablist" aria-label="Project sections">
              {([
                ["overview", "Overview"],
                ["assets", "Asset Register"],
                ["milestones", "Milestones"],
              ] as const).map(([tab, label]) => (
                <button
                  key={tab}
                  type="button"
                  role="tab"
                  aria-selected={activeProjectTab === tab}
                  onClick={() => setActiveProjectTab(tab)}
                  className={`border-b-2 px-4 py-3 text-sm font-medium ${
                    activeProjectTab === tab
                      ? "border-primary text-primary"
                      : "border-transparent text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_300px]">
              <section className="min-w-0 space-y-6">
{activeProjectTab === "overview" && (
                <div className="rounded-lg border p-5">
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="font-semibold">Project progress</h2>
                    <span className="text-sm font-semibold">
                      {Math.round(project.percent_complete)}%
                    </span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-muted">
                    <div
                      className="h-full rounded-full bg-primary"
                      style={{ width: `${Math.max(0, Math.min(100, project.percent_complete))}%` }}
                    />
                  </div>
                </div>
                )}

{activeProjectTab === "assets" && (
                <section className="space-y-4 rounded-lg border p-5">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h2 className="font-semibold">Asset Register</h2>
                      <p className="text-sm text-muted-foreground">
                        {assets.length} registered equipment assets
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setAssetModalOpen(true)}
                      className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground"
                    >
                      + Bulk register assets
                    </button>
                  </div>

                  <div className="flex flex-wrap gap-4 text-xs">
                    <span className="text-green-700">● Warranty valid</span>
                    <span className="text-amber-600">● Expires within 30 days</span>
                    <span className="text-destructive">● Warranty expired</span>
                  </div>

                  {assetsLoading ? (
                    <p className="text-sm text-muted-foreground">Loading assets...</p>
                  ) : assets.length === 0 ? (
                    <EmptyState
                      title="No equipment registered"
                      description="Register installed equipment using serial numbers and warranty dates."
                    />
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-sm">
                        <thead className="bg-muted/50">
                          <tr>
                            <th className="px-3 py-3 font-medium">Serial number</th>
                            <th className="px-3 py-3 font-medium">Installation</th>
                            <th className="px-3 py-3 font-medium">Warranty start</th>
                            <th className="px-3 py-3 font-medium">Warranty end</th>
                            <th className="px-3 py-3 font-medium">Warranty status</th>
                          </tr>
                        </thead>
                        <tbody>
                          {assets.map((asset) => {
                            const today = new Date().toISOString().slice(0, 10)
                            const expiryLimit = new Date()
                            expiryLimit.setDate(expiryLimit.getDate() + 30)
                            const expiryLimitDate = expiryLimit.toISOString().slice(0, 10)
                            const warrantyStatus = !asset.warranty_end_date
                              ? "No warranty date"
                              : asset.warranty_end_date < today
                                ? "Expired"
                                : asset.warranty_end_date <= expiryLimitDate
                                  ? "Expiring soon"
                                  : "Valid"
                            const warrantyClass = warrantyStatus === "Expired"
                              ? "text-destructive"
                              : warrantyStatus === "Expiring soon"
                                ? "text-amber-600"
                                : warrantyStatus === "Valid"
                                  ? "text-green-700"
                                  : "text-muted-foreground"

                            return (
                              <tr key={asset.id} className="border-t">
                                <td className="px-3 py-3 font-medium">{asset.serial_number}</td>
                                <td className="px-3 py-3">{dateLabel(asset.installation_date)}</td>
                                <td className="px-3 py-3">{dateLabel(asset.warranty_start_date)}</td>
                                <td className="px-3 py-3">{dateLabel(asset.warranty_end_date)}</td>
                                <td className={`px-3 py-3 font-medium ${warrantyClass}`}>
                                  {warrantyStatus}
                                </td>
                              </tr>
                            )
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}
                </section>
                )}

{activeProjectTab === "milestones" && (
                  <>
                <section className="rounded-lg border p-5">
                  <h2 className="mb-5 font-semibold">Milestone timeline</h2>
                  {project.milestones.length === 0 ? (
                    <EmptyState
                      title="No milestones configured"
                      description="Select a milestone template when creating a project."
                    />
                  ) : (
                    <div className="overflow-x-auto pb-3">
                      <div className="flex min-w-max items-start">
                        {project.milestones.map((milestone, index) => (
                          <div key={milestone.id} className="flex w-44 items-start">
                            <div className="flex w-full flex-col items-center text-center">
                              <div
                                className={`flex h-9 w-9 items-center justify-center rounded-full border-2 text-sm font-semibold ${
                                  milestone.status === "Complete"
                                    ? "border-green-600 bg-green-600 text-white"
                                    : milestone.status === "In Progress"
                                      ? "border-primary text-primary"
                                      : "border-muted-foreground/40 text-muted-foreground"
                                }`}
                              >
                                {milestone.status === "Complete" ? "✓" : index + 1}
                              </div>
                              <p className="mt-2 px-2 text-sm font-medium">
                                {milestone.name}
                              </p>
                              <p className="mt-1 text-xs text-muted-foreground">
                                {milestone.status}
                              </p>
                            </div>
                            {index < project.milestones.length - 1 && (
                              <div className="mt-4 h-0.5 w-5 shrink-0 bg-border" />
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </section>

                <section className="space-y-3">
                  <h2 className="font-semibold">Milestones and tasks</h2>
                  {project.milestones.map((milestone) => (
                    <details key={milestone.id} className="rounded-lg border" open>
                      <summary className="flex cursor-pointer flex-wrap items-center justify-between gap-3 p-4">
                        <div>
                          <span className="font-medium">{milestone.name}</span>
                          {milestone.is_mandatory && (
                            <span className="ml-2 text-xs text-muted-foreground">
                              Mandatory
                            </span>
                          )}
                        </div>
                        <span className="text-sm text-muted-foreground">
                          {milestone.status} · {milestone.tasks.length} tasks
                        </span>
                      </summary>
                      <div className="space-y-3 border-t px-4 py-3">
                        {milestone.description && (
                          <p className="text-sm text-muted-foreground">
                            {milestone.description}
                          </p>
                        )}
                        {milestone.tasks.length === 0 ? (
                          <p className="text-sm text-muted-foreground">No tasks yet.</p>
                        ) : milestone.tasks.map((task) => (
                          <div key={task.id} className="flex flex-wrap items-center justify-between gap-3 text-sm">
                            <span>{task.title}</span>
                            <select
                              aria-label={`Status for task ${task.title}`}
                              value={task.status}
                              onChange={(event) => void updateTask(task, event.target.value)}
                              className="rounded-md border bg-background px-3 py-2 text-sm"
                            >
                              <option>Pending</option>
                              <option>In Progress</option>
                              <option>Complete</option>
                              <option>Blocked</option>
                            </select>
                          </div>
                        ))}
                        <div className="flex flex-wrap items-center gap-3 pt-2">
                          <select
                            aria-label={`Status for ${milestone.name}`}
                            value={milestone.status}
                            onChange={(event) => void updateMilestone(milestone, event.target.value)}
                            className="rounded-md border bg-background px-3 py-2 text-sm"
                          >
                            <option>Pending</option>
                            <option>In Progress</option>
                            <option>Complete</option>
                          </select>
                          <button
                            type="button"
                            onClick={() => void addTask(milestone)}
                            className="rounded-md border px-3 py-2 text-sm hover:bg-accent"
                          >
                            + Add task
                          </button>
                        </div>
                      </div>
                    </details>
                  ))}
                </section>
                  </>
                )}
              </section>

              <aside className="h-fit space-y-5 rounded-lg border p-5">
                <h2 className="font-semibold">Project information</h2>
                <div className="space-y-3 text-sm">
                  <div>
                    <p className="text-muted-foreground">Project number</p>
                    <p className="font-medium">{project.project_number}</p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Status</p>
                    <p>{project.status}</p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Start date</p>
                    <p>{dateLabel(project.start_date)}</p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Target completion</p>
                    <p>{dateLabel(project.target_completion_date)}</p>
                  </div>
                </div>
                <div className="border-t pt-4">
                  <h3 className="mb-3 text-sm font-semibold">Quick links</h3>
                  <div className="flex flex-col gap-2 text-sm">
                    <Link to="/app/customers" className="text-primary hover:underline">
                      Customer management →
                    </Link>
                    <Link to="/app/inventory" className="text-primary hover:underline">
                      Material inventory →
                    </Link>
                    <Link to="/app/surveys" className="text-primary hover:underline">
                      Site surveys →
                    </Link>
                  </div>
                </div>
              </aside>
            </div>

            {assetModalOpen && (
              <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
                <section
                  role="dialog"
                  aria-modal="true"
                  aria-labelledby="asset-modal-title"
                  className="w-full max-w-2xl rounded-lg bg-background p-6 shadow-xl"
                >
                  <div className="mb-4 flex items-center justify-between gap-3">
                    <h2 id="asset-modal-title" className="text-lg font-semibold">
                      Bulk register equipment
                    </h2>
                    <button
                      type="button"
                      onClick={() => setAssetModalOpen(false)}
                      className="rounded-md border px-3 py-2 text-sm"
                    >
                      Close
                    </button>
                  </div>

                  <p className="mb-3 text-sm text-muted-foreground">
                    Paste tab-separated rows from a spreadsheet. Use this column order:
                    Serial number, Installation date, Warranty start date, Warranty end date, Notes.
                    Dates must use YYYY-MM-DD format. The first column is required.
                  </p>

                  <form onSubmit={submitBulkAssets} className="space-y-4">
                    <textarea
                      required
                      rows={10}
                      value={assetBulkText}
                      onChange={(event) => setAssetBulkText(event.target.value)}
                      placeholder={"SN-001\t2026-01-10\t2026-01-10\t2031-01-10\tInverter"}
                      className="w-full rounded-md border bg-background p-3 font-mono text-sm"
                    />
                    <div className="flex justify-end gap-3">
                      <button
                        type="button"
                        onClick={() => setAssetModalOpen(false)}
                        className="rounded-md border px-4 py-2 text-sm"
                      >
                        Cancel
                      </button>
                      <button
                        type="submit"
                        disabled={assetsSaving || !assetBulkText.trim()}
                        className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
                      >
                        {assetsSaving ? "Registering..." : "Register assets"}
                      </button>
                    </div>
                  </form>
                </section>
              </div>
            )}
          </>
        ) : (
          <EmptyState title="Project not found" description="The project could not be loaded." />
        )}
      </div>
    )
  }

  const rows = projects.map((item) => ({
    id: item.id,
    number: item.project_number,
    name: (
      <Link to={`/app/projects/${item.id}`} className="font-medium text-primary hover:underline">
        {item.name}
      </Link>
    ),
    status: item.status,
    progress: `${Math.round(item.percent_complete)}%`,
    target: dateLabel(item.target_completion_date),
  }))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Projects"
        description="Plan, track and manage solar EPC project delivery."
      actions={<CsvExportButton resource="projects" />}
      />
      {error && <ErrorBanner message={error} />}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <input
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search project name or number"
          className="w-full max-w-sm rounded-md border bg-background px-3 py-2 text-sm"
        />
        <button
          type="button"
          onClick={() => setFormOpen(true)}
          className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground"
        >
          + New project
        </button>
      </div>
      {loading ? (
        <p className="py-8 text-sm text-muted-foreground">Loading projects...</p>
      ) : projects.length === 0 ? (
        <EmptyState
          title="No projects found"
          description="Create a project to start tracking milestones and delivery."
        />
      ) : (
        <DataTable
          columns={[
            { key: "number", label: "Project number" },
            { key: "name", label: "Project" },
            { key: "status", label: "Status" },
            { key: "progress", label: "Complete" },
            { key: "target", label: "Target date" },
          ]}
          rows={rows}
          rowKey="id"
        />
      )}

      {formOpen && (
        <div className="fixed inset-0 z-40 flex justify-end bg-black/50">
          <section className="h-full w-full max-w-xl overflow-y-auto bg-background p-6 shadow-xl">
            <div className="mb-6 flex items-center justify-between">
              <h2 className="text-xl font-semibold">Create project</h2>
              <button type="button" onClick={() => setFormOpen(false)} className="rounded-md border px-3 py-2 text-sm">
                Close
              </button>
            </div>
            <form onSubmit={createProject} className="space-y-4">
              <label className="block space-y-1 text-sm">
                <span>Customer *</span>
                <select required value={customerId} onChange={(event) => setCustomerId(event.target.value)} className="w-full rounded-md border bg-background px-3 py-2">
                  <option value="">Select customer</option>
                  {customers.map((customer) => (
                    <option key={customer.id} value={customer.id}>{customer.name}</option>
                  ))}
                </select>
              </label>
              <label className="block space-y-1 text-sm">
                <span>Project number *</span>
                <input required value={projectNumber} onChange={(event) => setProjectNumber(event.target.value)} className="w-full rounded-md border bg-background px-3 py-2" />
              </label>
              <label className="block space-y-1 text-sm">
                <span>Project name *</span>
                <input required value={name} onChange={(event) => setName(event.target.value)} className="w-full rounded-md border bg-background px-3 py-2" />
              </label>
              <label className="block space-y-1 text-sm">
                <span>Description</span>
                <textarea value={description} onChange={(event) => setDescription(event.target.value)} rows={3} className="w-full rounded-md border bg-background px-3 py-2" />
              </label>
              <label className="block space-y-1 text-sm">
                <span>Start date</span>
                <input type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} className="w-full rounded-md border bg-background px-3 py-2" />
              </label>
              <label className="block space-y-1 text-sm">
                <span>Target completion date</span>
                <input type="date" value={targetDate} onChange={(event) => setTargetDate(event.target.value)} className="w-full rounded-md border bg-background px-3 py-2" />
              </label>
              <label className="block space-y-1 text-sm">
                <span>Milestone template</span>
                <select value={template} onChange={(event) => setTemplate(event.target.value)} className="w-full rounded-md border bg-background px-3 py-2">
                  <option value="">No template</option>
                  {Object.keys(templates).map((key) => (
                    <option key={key} value={key}>{key}</option>
                  ))}
                </select>
              </label>
              {Object.keys(templates).length === 0 && (
                <p className="text-xs text-muted-foreground">
                  No milestone templates are configured in tenant settings.
                </p>
              )}
              <div className="flex justify-end gap-3 border-t pt-4">
                <button type="button" onClick={() => setFormOpen(false)} className="rounded-md border px-4 py-2 text-sm">
                  Cancel
                </button>
                <button disabled={saving} type="submit" className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50">
                  {saving ? "Creating..." : "Create project"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
    </div>
  )
}
