import { useCallback, useEffect, useMemo, useState } from "react"
import axios from "axios"

import { api } from "@/lib/api"
import { PageHeader } from "@/components/shared/PageHeader"
import { ErrorBanner } from "@/components/shared/ErrorBanner"
import { useAuth } from "@/contexts/useAuth"

interface Project {
  id: string
  name: string
  project_number: string
  status: string
}

interface Material {
  id: string
  sku: string
  name: string
  category: string
  make: string | null
  model: string | null
  unit_of_measure: string
  is_active: boolean
}

interface Design {
  id: string
  project_id: string
  version: number
  title: string
  design_notes: string | null
  panel_quantity: number
  panel_wattage_wp: number
  dc_capacity_kwp: number
  inverter_capacity_kw: number
  structural_clearance_confirmed: boolean
  electrical_clearance_confirmed: boolean
  status: string
  approved_by_user_id: string | null
  approved_at: string | null
  created_at: string
  updated_at: string
}

interface Attachment {
  id: string
  file_name: string
  content_type: string
  attachment_type: string
  file_size_bytes: number
}

interface BomItem {
  id: string
  material_id: string
  line_number: number
  material_sku: string
  material_name: string
  unit_of_measure: string
  quantity: number
  notes: string | null
}

interface DesignDetail {
  design: Design
  attachments: Attachment[]
  bom_items: BomItem[]
  versions: Design[]
}

interface BomDraft {
  material_id: string
  quantity: string
  notes: string
}

const attachmentTypes = [
  { value: "panel_layout", label: "Panel layout" },
  { value: "structure_drawing", label: "Structure drawing" },
  { value: "electrical_diagram", label: "Electrical diagram" },
  { value: "other", label: "Other design file" },
]

function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === "string") return detail
    if (detail) return JSON.stringify(detail)
    return error.message
  }
  return error instanceof Error
    ? error.message
    : "An unexpected error occurred."
}

function formatDate(value: string | null | undefined): string {
  return value ? new Date(value).toLocaleString() : "—"
}

function statusClass(status: string): string {
  if (status === "Approved") return "bg-green-100 text-green-800"
  if (status === "Review") return "bg-amber-100 text-amber-800"
  return "bg-slate-100 text-slate-700"
}

export default function DesignManagementPage() {
  const { user } = useAuth()

  const [projects, setProjects] = useState<Project[]>([])
  const [materials, setMaterials] = useState<Material[]>([])
  const [projectId, setProjectId] = useState("")
  const [designs, setDesigns] = useState<Design[]>([])
  const [detail, setDetail] = useState<DesignDetail | null>(null)
  const [selectedId, setSelectedId] = useState("")
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [title, setTitle] = useState("")
  const [designNotes, setDesignNotes] = useState("")
  const [panelQuantity, setPanelQuantity] = useState("0")
  const [panelWattage, setPanelWattage] = useState("0")
  const [dcCapacity, setDcCapacity] = useState("0")
  const [inverterCapacity, setInverterCapacity] = useState("0")
  const [structuralClearance, setStructuralClearance] = useState(false)
  const [electricalClearance, setElectricalClearance] = useState(false)
  const [bomDraft, setBomDraft] = useState<BomDraft[]>([])

  const isDraft = detail?.design.status === "Draft"
  const canRecordClearances =
    user?.role === "tenant_admin" || user?.role === "project_manager"
  const isReview = detail?.design.status === "Review"
  const calculatedCapacity = useMemo(() => {
    const quantity = Number(panelQuantity)
    const wattage = Number(panelWattage)
    if (!Number.isFinite(quantity) || !Number.isFinite(wattage)) return 0
    return quantity * wattage / 1000
  }, [panelQuantity, panelWattage])

  const capacityDifference = Number(dcCapacity) > 0
    ? Math.abs(calculatedCapacity - Number(dcCapacity)) / Number(dcCapacity)
    : 1

  const capacityValid =
    calculatedCapacity > 0 &&
    Number(dcCapacity) > 0 &&
    capacityDifference <= 0.01

  const loadProjectsAndMaterials = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [projectResponse, materialResponse] = await Promise.all([
        api.get<Project[]>("/api/v1/projects"),
        api.get<Material[]>("/api/v1/inventory/materials"),
      ])
      setProjects(projectResponse.data)
      setMaterials(materialResponse.data.filter((item) => item.is_active))
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setLoading(false)
    }
  }, [])

  const loadDesigns = useCallback(async () => {
    if (!projectId) {
      setDesigns([])
      setDetail(null)
      setSelectedId("")
      return
    }

    setError(null)
    try {
      const response = await api.get<Design[]>(
        `/api/v1/projects/${projectId}/designs`,
      )
      setDesigns(response.data)
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }, [projectId])

  const loadDetail = useCallback(async (designId: string) => {
    setError(null)
    try {
      const response = await api.get<DesignDetail>(
        `/api/v1/designs/${designId}`,
      )
      setDetail(response.data)
      setSelectedId(designId)

      const design = response.data.design
      setTitle(design.title)
      setDesignNotes(design.design_notes ?? "")
      setPanelQuantity(String(design.panel_quantity))
      setPanelWattage(String(design.panel_wattage_wp))
      setDcCapacity(String(design.dc_capacity_kwp))
      setInverterCapacity(String(design.inverter_capacity_kw))
      setStructuralClearance(design.structural_clearance_confirmed)
      setElectricalClearance(design.electrical_clearance_confirmed)
      setBomDraft(response.data.bom_items.map((item) => ({
        material_id: item.material_id,
        quantity: String(item.quantity),
        notes: item.notes ?? "",
      })))
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }, [])

  useEffect(() => {
    void loadProjectsAndMaterials()
  }, [loadProjectsAndMaterials])

  useEffect(() => {
    void loadDesigns()
  }, [loadDesigns])

  async function createDesign() {
    if (!projectId || !title.trim() || !capacityValid) return

    setSaving(true)
    setError(null)
    try {
      const response = await api.post<Design>(
        `/api/v1/projects/${projectId}/designs`,
        {
          title: title.trim(),
          design_notes: designNotes.trim() || null,
          panel_quantity: Number(panelQuantity),
          panel_wattage_wp: Number(panelWattage),
          dc_capacity_kwp: Number(dcCapacity),
          inverter_capacity_kw: Number(inverterCapacity) > 0 ? Number(inverterCapacity) : null,
        },
      )
      await loadDesigns()
      await loadDetail(response.data.id)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function saveDraft() {
    if (!detail || !isDraft) return

    setSaving(true)
    setError(null)
    try {
      await api.patch(`/api/v1/designs/${detail.design.id}`, {
        title: title.trim(),
        design_notes: designNotes.trim() || null,
        panel_quantity: Number(panelQuantity),
        panel_wattage_wp: Number(panelWattage),
        dc_capacity_kwp: Number(dcCapacity),
        inverter_capacity_kw: Number(inverterCapacity) > 0 ? Number(inverterCapacity) : null,
      })

      await api.put(`/api/v1/designs/${detail.design.id}/bom`, {
        items: bomDraft.map((item) => ({
          material_id: item.material_id,
          quantity: Number(item.quantity),
          notes: item.notes.trim() || null,
        })),
      })

      await loadDetail(detail.design.id)
      await loadDesigns()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function submitForReview() {
    if (!detail) return
    setSaving(true)
    setError(null)
    try {
      await saveDraft()
      await api.post(`/api/v1/designs/${detail.design.id}/submit`)
      await loadDetail(detail.design.id)
      await loadDesigns()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function saveClearances() {
    if (!detail || !isReview || !canRecordClearances) return

    setSaving(true)
    setError(null)
    try {
      await api.put(`/api/v1/designs/${detail.design.id}/clearances`, {
        structural_clearance_confirmed: structuralClearance,
        electrical_clearance_confirmed: electricalClearance,
      })
      await loadDetail(detail.design.id)
      await loadDesigns()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function approveDesign() {
    if (!detail) return
    setSaving(true)
    setError(null)
    try {
      await api.post(`/api/v1/designs/${detail.design.id}/approve`)
      await loadDetail(detail.design.id)
      await loadDesigns()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function uploadAttachment(
    file: File,
    attachmentType: string,
  ) {
    if (!detail || !isDraft) return

    setSaving(true)
    setError(null)
    try {
      const request = {
        file_name: file.name,
        content_type: file.type,
        attachment_type: attachmentType,
        file_size_bytes: file.size,
      }

      const urlResponse = await api.post<{
        upload_url: string
        s3_key: string
      }>(
        `/api/v1/designs/${detail.design.id}/attachments/upload-url`,
        request,
      )

      const uploadResponse = await fetch(urlResponse.data.upload_url, {
        method: "PUT",
        headers: { "Content-Type": file.type },
        body: file,
      })

      if (!uploadResponse.ok) {
        throw new Error(`S3 upload failed: ${uploadResponse.status}`)
      }

      await api.post(
        `/api/v1/designs/${detail.design.id}/attachments`,
        { ...request, s3_key: urlResponse.data.s3_key },
      )

      await loadDetail(detail.design.id)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function openAttachment(attachmentId: string) {
    if (!detail) return
    setError(null)
    try {
      const response = await api.get<{ view_url: string }>(
        `/api/v1/designs/${detail.design.id}/attachments/${attachmentId}/view-url`,
      )
      window.open(response.data.view_url, "_blank", "noopener,noreferrer")
    } catch (cause) {
      setError(errorMessage(cause))
    }
  }

  function addBomLine() {
    setBomDraft((current) => [
      ...current,
      { material_id: "", quantity: "1", notes: "" },
    ])
  }

  function updateBomLine(index: number, patch: Partial<BomDraft>) {
    setBomDraft((current) => current.map((item, i) =>
      i === index ? { ...item, ...patch } : item,
    ))
  }

  function removeBomLine(index: number) {
    setBomDraft((current) => current.filter((_, i) => i !== index))
  }

  const selectedProject = projects.find((project) => project.id === projectId)

  return (
    <div className="space-y-6">
      <PageHeader
        title="Solar Design"
        description="Manage design records, engineering clearances, attachments and approved Bills of Materials."
      />

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <p className="py-8 text-sm text-muted-foreground">
          Loading projects and material catalogue...
        </p>
      ) : (
        <>
          <section className="rounded-lg border p-5">
            <label className="mb-2 block text-sm font-medium" htmlFor="design-project">
              Select project
            </label>
            <select
              id="design-project"
              value={projectId}
              onChange={(event) => {
                setProjectId(event.target.value)
                setDetail(null)
                setSelectedId("")
                setTitle("")
              }}
              className="w-full max-w-xl rounded-md border bg-background px-3 py-2 text-sm"
            >
              <option value="">Choose a project</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.project_number} · {project.name}
                </option>
              ))}
            </select>
          </section>

          {projectId && (
            <div className="grid gap-6 xl:grid-cols-[280px_minmax(0,1fr)]">
              <aside className="space-y-4">
                <div className="rounded-lg border p-4">
                  <h2 className="font-semibold">Design versions</h2>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {selectedProject?.name}
                  </p>

                  <div className="mt-4 space-y-2">
                    {designs.map((design) => (
                      <button
                        key={design.id}
                        type="button"
                        onClick={() => void loadDetail(design.id)}
                        className={`w-full rounded-md border p-3 text-left ${
                          selectedId === design.id ? "border-primary bg-accent" : ""
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-medium">
                            Version {design.version}
                          </span>
                          <span className={`rounded px-2 py-1 text-xs ${statusClass(design.status)}`}>
                            {design.status}
                          </span>
                        </div>
                        <p className="mt-1 text-sm">{design.title}</p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          {formatDate(design.created_at)}
                        </p>
                      </button>
                    ))}

                    {designs.length === 0 && (
                      <p className="text-sm text-muted-foreground">
                        No design records for this project yet.
                      </p>
                    )}
                  </div>
                </div>

                <div className="rounded-lg border p-4">
                  <h3 className="font-semibold">Create design version</h3>
                  <label className="mt-3 block text-sm" htmlFor="new-design-title">
                    Design title
                  </label>
                  <input
                    id="new-design-title"
                    value={title}
                    onChange={(event) => setTitle(event.target.value)}
                    placeholder="e.g. Rooftop PV design"
                    className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm"
                  />

                  <label className="mt-3 block text-sm" htmlFor="new-panel-quantity">
                    Panel quantity
                  </label>
                  <input
                    id="new-panel-quantity"
                    type="number"
                    min="1"
                    value={panelQuantity}
                    onChange={(event) => setPanelQuantity(event.target.value)}
                    className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm"
                  />

                  <label className="mt-3 block text-sm" htmlFor="new-panel-wattage">
                    Panel wattage (Wp)
                  </label>
                  <input
                    id="new-panel-wattage"
                    type="number"
                    min="1"
                    step="0.01"
                    value={panelWattage}
                    onChange={(event) => setPanelWattage(event.target.value)}
                    className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm"
                  />

                  <label className="mt-3 block text-sm" htmlFor="new-dc-capacity">
                    DC capacity (kWp)
                  </label>
                  <input
                    id="new-dc-capacity"
                    type="number"
                    min="0.001"
                    step="0.001"
                    value={dcCapacity}
                    onChange={(event) => setDcCapacity(event.target.value)}
                    className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm"
                  />

                  <p className={`mt-2 text-xs ${capacityValid ? "text-green-700" : "text-destructive"}`}>
                    Calculated: {calculatedCapacity.toFixed(3)} kWp ·
                    {capacityValid ? " Within ±1%" : " Check capacity"}
                  </p>

                  <label className="mt-3 block text-sm" htmlFor="new-inverter-capacity">
                    Inverter capacity (kW, optional)
                  </label>
                  <input
                    id="new-inverter-capacity"
                    type="number"
                    min="0.001"
                    step="0.001"
                    value={inverterCapacity}
                    onChange={(event) => setInverterCapacity(event.target.value)}
                    className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm"
                  />

                  <button
                    type="button"
                    disabled={saving || !title.trim() || !capacityValid}
                    onClick={() => void createDesign()}
                    className="mt-3 w-full rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground disabled:opacity-50"
                  >
                    Create draft
                  </button>
                </div>
              </aside>

              <main className="min-w-0 space-y-6">
                {!detail ? (
                  <div className="rounded-lg border p-8 text-center text-sm text-muted-foreground">
                    Select a design version or create a new draft.
                  </div>
                ) : (
                  <>
                    <section className="rounded-lg border p-5">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div>
                          <h2 className="text-lg font-semibold">{detail.design.title}</h2>
                          <p className="text-sm text-muted-foreground">
                            Version {detail.design.version} · Updated {formatDate(detail.design.updated_at)}
                          </p>
                        </div>
                        <span className={`rounded px-3 py-1 text-sm ${statusClass(detail.design.status)}`}>
                          {detail.design.status}
                        </span>
                      </div>

                      <div className="mt-5 grid gap-4 md:grid-cols-2">
                        <div>
                          <label className="text-sm font-medium" htmlFor="design-title">
                            Design title
                          </label>
                          <input
                            id="design-title"
                            value={title}
                            disabled={!isDraft}
                            onChange={(event) => setTitle(event.target.value)}
                            className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm disabled:opacity-70"
                          />
                        </div>
                        <div>
                          <label className="text-sm font-medium" htmlFor="inverter-capacity">
                            Inverter capacity (kW)
                          </label>
                          <input
                            id="inverter-capacity"
                            type="number"
                            min="0"
                            step="0.01"
                            value={inverterCapacity}
                            disabled={!isDraft}
                            onChange={(event) => setInverterCapacity(event.target.value)}
                            className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm disabled:opacity-70"
                          />
                        </div>
                        <div>
                          <label className="text-sm font-medium" htmlFor="panel-quantity">
                            Panel quantity
                          </label>
                          <input
                            id="panel-quantity"
                            type="number"
                            min="1"
                            value={panelQuantity}
                            disabled={!isDraft}
                            onChange={(event) => setPanelQuantity(event.target.value)}
                            className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm disabled:opacity-70"
                          />
                        </div>
                        <div>
                          <label className="text-sm font-medium" htmlFor="panel-wattage">
                            Panel wattage (Wp)
                          </label>
                          <input
                            id="panel-wattage"
                            type="number"
                            min="1"
                            value={panelWattage}
                            disabled={!isDraft}
                            onChange={(event) => setPanelWattage(event.target.value)}
                            className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm disabled:opacity-70"
                          />
                        </div>
                        <div>
                          <label className="text-sm font-medium" htmlFor="dc-capacity">
                            DC capacity (kWp)
                          </label>
                          <input
                            id="dc-capacity"
                            type="number"
                            min="0"
                            step="0.001"
                            value={dcCapacity}
                            disabled={!isDraft}
                            onChange={(event) => setDcCapacity(event.target.value)}
                            className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm disabled:opacity-70"
                          />
                        </div>
                        <div className="rounded-md bg-muted p-3">
                          <p className="text-xs text-muted-foreground">
                            Calculated DC capacity
                          </p>
                          <p className="mt-1 text-xl font-semibold">
                            {calculatedCapacity.toFixed(3)} kWp
                          </p>
                          <p className={`mt-1 text-xs ${capacityValid ? "text-green-700" : "text-destructive"}`}>
                            {capacityValid
                              ? "Within the permitted ±1% tolerance"
                              : "Capacity does not match within ±1%"}
                          </p>
                        </div>
                      </div>

                      <label className="mt-4 block text-sm font-medium" htmlFor="design-notes">
                        Design notes
                      </label>
                      <textarea
                        id="design-notes"
                        rows={3}
                        value={designNotes}
                        disabled={!isDraft}
                        onChange={(event) => setDesignNotes(event.target.value)}
                        className="mt-1 w-full rounded-md border bg-background px-3 py-2 text-sm disabled:opacity-70"
                      />
                    </section>

                    <section className="rounded-lg border p-5">
                      <h3 className="font-semibold">Engineering clearances</h3>
                      <p className="mt-1 text-xs text-muted-foreground">
                        These are explicit human confirmations, not automated engineering certification.
                        They can be recorded by an authorized reviewer while the design is in Review.
                      </p>
                      {isReview && !canRecordClearances && (
                        <p className="mt-2 text-xs text-muted-foreground">
                          Only a Tenant Admin or Project Manager can record these confirmations.
                        </p>
                      )}
                      {isReview && canRecordClearances && (
                        <p className="mt-2 text-xs text-amber-700">
                          Workflow test project: test confirmations are not actual engineering sign-offs.
                        </p>
                      )}
                      <div className="mt-4 space-y-3">
                        <label className="flex items-start gap-3 text-sm">
                          <input
                            type="checkbox"
                            checked={structuralClearance}
                            disabled={!isReview || !canRecordClearances || saving}
                            onChange={(event) => setStructuralClearance(event.target.checked)}
                            className="mt-1"
                          />
                          <span>
                            Structural suitability and wind-loading review completed by a qualified reviewer.
                          </span>
                        </label>
                        <label className="flex items-start gap-3 text-sm">
                          <input
                            type="checkbox"
                            checked={electricalClearance}
                            disabled={!isReview || !canRecordClearances || saving}
                            onChange={(event) => setElectricalClearance(event.target.checked)}
                            className="mt-1"
                          />
                          <span>
                            Electrical protection and applicable code-compliance review completed by a qualified reviewer.
                          </span>
                        </label>
                      </div>
                    </section>

                    <section className="rounded-lg border p-5">
                      <div className="flex items-center justify-between gap-3">
                        <div>
                          <h3 className="font-semibold">Design attachments</h3>
                          <p className="mt-1 text-xs text-muted-foreground">
                            PDF, JPEG and PNG files; other files may also be uploaded in the Other slot.
                          </p>
                        </div>
                      </div>

                      <div className="mt-4 grid gap-4 md:grid-cols-2">
                        {attachmentTypes.map((type) => (
                          <div key={type.value} className="rounded-md border p-3">
                            <p className="text-sm font-medium">{type.label}</p>
                            {isDraft && (
                              <input
                                type="file"
                                className="mt-2 block w-full text-xs"
                                accept={type.value === "other"
                                  ? ".pdf,.jpg,.jpeg,.png,.docx"
                                  : ".pdf,.jpg,.jpeg,.png"}
                                disabled={saving}
                                onChange={(event) => {
                                  const file = event.target.files?.[0]
                                  if (file) void uploadAttachment(file, type.value)
                                  event.target.value = ""
                                }}
                              />
                            )}
                            <div className="mt-2 space-y-1">
                              {detail.attachments
                                .filter((attachment) => attachment.attachment_type === type.value)
                                .map((attachment) => (
                                  <button
                                    key={attachment.id}
                                    type="button"
                                    onClick={() => void openAttachment(attachment.id)}
                                    className="block text-left text-xs text-primary hover:underline"
                                  >
                                    {attachment.file_name}
                                  </button>
                                ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    </section>

                    <section className="rounded-lg border p-5">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div>
                          <h3 className="font-semibold">Bill of Materials</h3>
                          <p className="mt-1 text-xs text-muted-foreground">
                            Select actual catalogue materials and enter engineer-defined quantities.
                          </p>
                        </div>
                        {isDraft && (
                          <button
                            type="button"
                            onClick={addBomLine}
                            className="rounded-md border px-3 py-2 text-sm hover:bg-accent"
                          >
                            Add material
                          </button>
                        )}
                      </div>

                      {isDraft ? (
                        <div className="mt-4 space-y-3">
                          {bomDraft.map((item, index) => (
                            <div key={index} className="grid gap-2 rounded-md border p-3 md:grid-cols-[minmax(0,1fr)_110px_minmax(0,1fr)_auto]">
                              <select
                                value={item.material_id}
                                onChange={(event) => updateBomLine(index, { material_id: event.target.value })}
                                className="min-w-0 rounded-md border bg-background px-2 py-2 text-sm"
                              >
                                <option value="">Select catalogue material</option>
                                {materials.map((material) => (
                                  <option key={material.id} value={material.id}>
                                    {material.sku} · {material.name}
                                  </option>
                                ))}
                              </select>
                              <input
                                type="number"
                                min="0.001"
                                step="0.001"
                                value={item.quantity}
                                onChange={(event) => updateBomLine(index, { quantity: event.target.value })}
                                aria-label="Material quantity"
                                className="rounded-md border bg-background px-2 py-2 text-sm"
                              />
                              <input
                                value={item.notes}
                                onChange={(event) => updateBomLine(index, { notes: event.target.value })}
                                placeholder="Notes (optional)"
                                className="rounded-md border bg-background px-2 py-2 text-sm"
                              />
                              <button
                                type="button"
                                onClick={() => removeBomLine(index)}
                                className="rounded-md border px-3 py-2 text-sm hover:bg-accent"
                              >
                                Remove
                              </button>
                            </div>
                          ))}
                          {bomDraft.length === 0 && (
                            <p className="text-sm text-muted-foreground">
                              No materials selected yet.
                            </p>
                          )}
                        </div>
                      ) : (
                        <div className="mt-4 overflow-x-auto">
                          <table className="w-full text-left text-sm">
                            <thead>
                              <tr className="border-b text-muted-foreground">
                                <th className="py-2 pr-3">SKU</th>
                                <th className="py-2 pr-3">Material</th>
                                <th className="py-2 pr-3">Quantity</th>
                                <th className="py-2 pr-3">Unit</th>
                              </tr>
                            </thead>
                            <tbody>
                              {detail.bom_items.map((item) => (
                                <tr key={item.id} className="border-b">
                                  <td className="py-2 pr-3">{item.material_sku}</td>
                                  <td className="py-2 pr-3">{item.material_name}</td>
                                  <td className="py-2 pr-3">{item.quantity}</td>
                                  <td className="py-2 pr-3">{item.unit_of_measure}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </section>

                    <section className="flex flex-wrap gap-3 rounded-lg border p-5">
                      {isDraft && (
                        <>
                          <button
                            type="button"
                            disabled={saving || !capacityValid}
                            onClick={() => void saveDraft()}
                            className="rounded-md border px-4 py-2 text-sm disabled:opacity-50"
                          >
                            Save draft
                          </button>
                          <button
                            type="button"
                            disabled={
                              saving ||
                              !capacityValid ||
                              bomDraft.length === 0 ||
                              bomDraft.some((item) =>
                                !item.material_id ||
                                !(Number(item.quantity) > 0),
                              )
                            }
                            onClick={() => void submitForReview()}
                            className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50"
                          >
                            Submit for review
                          </button>
                        </>
                      )}

                      {detail.design.status === "Review" && canRecordClearances && (
                        <button
                          type="button"
                          disabled={saving}
                          onClick={() => void saveClearances()}
                          className="rounded-md border px-4 py-2 text-sm disabled:opacity-50"
                        >
                          Save clearances
                        </button>
                      )}

                      {detail.design.status === "Review" && (
                        <button
                          type="button"
                          disabled={saving}
                          onClick={() => void approveDesign()}
                          className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50"
                        >
                          Approve design
                        </button>
                      )}

                      {saving && (
                        <span className="self-center text-sm text-muted-foreground">
                          Saving...
                        </span>
                      )}
                    </section>

                    {detail.design.status === "Approved" && (
                      <p className="text-sm text-muted-foreground">
                        Approved on {formatDate(detail.design.approved_at)}.
                        This version and its BoM are read-only.
                      </p>
                    )}
                  </>
                )}
              </main>
            </div>
          )}
        </>
      )}
    </div>
  )
}
