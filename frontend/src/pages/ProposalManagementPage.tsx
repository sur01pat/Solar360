
import { useCallback, useEffect, useMemo, useRef, useState } from "react"
import { useLocation, useNavigate, useParams } from "react-router-dom"
import axios from "axios"

import { api } from "@/lib/api"
import { useAuth } from "@/contexts/useAuth"
import { PageHeader } from "@/components/shared/PageHeader"
import { CsvExportButton } from "@/components/shared/CsvExportButton"
import { DataTable } from "@/components/shared/DataTable"
import { EmptyState } from "@/components/shared/EmptyState"
import { ErrorBanner } from "@/components/shared/ErrorBanner"

interface TaxRate {
  id: string
  name: string
  percentage: number
  is_active: boolean
}

interface LineItem {
  id?: string
  description: string
  make_model: string
  quantity: string
  unit: string
  unit_price: string
  discount_percentage: string
  tax_rate_id: string
}

interface SavedLineItem {
  id: string
  description: string
  make_model: string | null
  quantity: number
  unit: string
  unit_price: number
  discount_percentage: number
  tax_rate_id: string
  tax_rate_name: string
  tax_percentage: number
  gross_amount: number
  discount_amount: number
  taxable_amount: number
  tax_amount: number
  line_total: number
}

interface Proposal {
  id: string
  customer_id: string
  site_id: string
  lead_id: string | null
  previous_version_id: string | null
  version: number
  status: string
  currency: string
  issue_date: string | null
  validity_date: string | null
  subtotal: number
  discount_total: number
  tax_total: number
  grand_total: number
  is_locked: boolean
  customer_comments: string | null
  line_items: SavedLineItem[]
}

interface Customer {
  id: string
  name: string
  email: string | null
  phone: string | null
  billing_address: string | null
  sites?: Site[]
}

interface Site {
  id: string
  address: string
  latitude: number | null
  longitude: number | null
}

interface BuilderLocationState {
  customerId?: string
  siteId?: string
  leadId?: string
}

interface PdfResponse {
  download_url: string
  expires_in_seconds: number
}

const emptyLine = (): LineItem => ({
  description: "",
  make_model: "",
  quantity: "1",
  unit: "Nos",
  unit_price: "0.00",
  discount_percentage: "0",
  tax_rate_id: "",
})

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

function money(value: number): number {
  return Math.round((value + Number.EPSILON) * 100) / 100
}

function formatCurrency(value: number, currency = "INR"): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
  }).format(value)
}

function calculateLine(item: LineItem, rate?: TaxRate) {
  const quantity = Number(item.quantity) || 0
  const unitPrice = Number(item.unit_price) || 0
  const discountPercentage = Number(item.discount_percentage) || 0
  const taxPercentage = rate?.percentage ?? 0

  const gross = money(quantity * unitPrice)
  const discount = money(gross * discountPercentage / 100)
  const taxable = money(gross - discount)
  const tax = money(taxable * taxPercentage / 100)

  return {
    gross,
    discount,
    taxable,
    tax,
    total: money(taxable + tax),
  }
}

export default function ProposalManagementPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const { proposalId } = useParams()
  const { user } = useAuth()

  const routeState = (location.state ?? {}) as BuilderLocationState
  const canWrite = ["tenant_admin", "sales"].includes(user?.role ?? "")

  const [proposals, setProposals] = useState<Proposal[]>([])
  const [proposal, setProposal] = useState<Proposal | null>(null)
  const [customer, setCustomer] = useState<Customer | null>(null)
  const [site, setSite] = useState<Site | null>(null)
  const [taxRates, setTaxRates] = useState<TaxRate[]>([])
  const [lines, setLines] = useState<LineItem[]>([emptyLine()])

  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  const [validityDate, setValidityDate] = useState("")
  const [decision, setDecision] = useState<"accepted" | "rejected">("accepted")
  const [customerComments, setCustomerComments] = useState("")
  const [decisionOpen, setDecisionOpen] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)

  const dirtyRef = useRef(false)
  const savingRef = useRef(false)

  const isBuilder = Boolean(proposalId) || Boolean(routeState.customerId)
  const isEditable = canWrite && (!proposal || (proposal.status === "draft" && !proposal.is_locked))

  const activeRates = useMemo(
    () => taxRates.filter((rate) => rate.is_active),
    [taxRates],
  )

  const totals = useMemo(() => {
    return lines.reduce(
      (result, line) => {
        const rate = activeRates.find((item) => item.id === line.tax_rate_id)
        const amount = calculateLine(line, rate)

        result.subtotal += amount.gross
        result.discount += amount.discount
        result.tax += amount.tax
        result.grand += amount.total

        return result
      },
      { subtotal: 0, discount: 0, tax: 0, grand: 0 },
    )
  }, [lines, activeRates])

  const loadProposals = useCallback(async () => {
    const response = await api.get<Proposal[]>("/api/v1/proposals/")
    setProposals(response.data)
  }, [])

  const loadTaxRates = useCallback(async () => {
    const response = await api.get<TaxRate[]>("/api/v1/proposals/tax-rates")
    setTaxRates(response.data)
  }, [])

  const loadCustomer = useCallback(async (customerId: string, siteId: string) => {
    const response = await api.get<Customer>(`/api/v1/customers/${customerId}`)
    setCustomer(response.data)
    setSite(response.data.sites?.find((item) => item.id === siteId) ?? null)
  }, [])

  const loadProposal = useCallback(async (id: string) => {
    const response = await api.get<Proposal>(`/api/v1/proposals/${id}`)
    const saved = response.data

    setProposal(saved)
    setLines(
      saved.line_items.length
        ? saved.line_items.map((item) => ({
            id: item.id,
            description: item.description,
            make_model: item.make_model ?? "",
            quantity: String(item.quantity),
            unit: item.unit,
            unit_price: String(item.unit_price),
            discount_percentage: String(item.discount_percentage),
            tax_rate_id: item.tax_rate_id,
          }))
        : [emptyLine()],
    )
    setValidityDate(saved.validity_date ?? "")
    setCustomerComments(saved.customer_comments ?? "")

    await loadCustomer(saved.customer_id, saved.site_id)
  }, [loadCustomer])

  useEffect(() => {
    let active = true

    async function initialize() {
      setLoading(true)
      setError(null)

      try {
        await Promise.all([
          loadProposals(),
          loadTaxRates(),
        ])

        if (proposalId) {
          await loadProposal(proposalId)
        } else if (routeState.customerId && routeState.siteId) {
          await loadCustomer(routeState.customerId, routeState.siteId)
        }
      } catch (cause) {
        if (active) setError(errorMessage(cause))
      } finally {
        if (active) setLoading(false)
      }
    }

    void initialize()

    return () => {
      active = false
    }
  }, [
    proposalId,
    routeState.customerId,
    routeState.siteId,
    loadProposals,
    loadTaxRates,
    loadCustomer,
    loadProposal,
  ])

  function updateLine(index: number, field: keyof LineItem, value: string) {
    setLines((current) =>
      current.map((line, position) =>
        position === index ? { ...line, [field]: value } : line,
      ),
    )
    dirtyRef.current = true
    setSuccess(null)
  }

  function addLine() {
    setLines((current) => [...current, emptyLine()])
    dirtyRef.current = true
  }

  function removeLine(index: number) {
    setLines((current) => current.filter((_, position) => position !== index))
    dirtyRef.current = true
  }

const payloadLines = useCallback(() => {
  return lines.map((line) => ({
    description: line.description.trim(),
    make_model: line.make_model.trim() || null,
    quantity: Number(line.quantity),
    unit: line.unit.trim(),
    unit_price: Number(line.unit_price),
    discount_percentage: Number(line.discount_percentage || "0"),
    tax_rate_id: line.tax_rate_id,
  }))
}, [lines])

const validateLines = useCallback((): string | null => {
  if (!lines.length) return "Add at least one proposal line item."

  for (const [index, line] of lines.entries()) {
    if (!line.description.trim()) return `Line ${index + 1}: description is required.`
    if (!(Number(line.quantity) > 0)) return `Line ${index + 1}: quantity must be greater than zero.`
    if (!line.unit.trim()) return `Line ${index + 1}: unit is required.`
    if (!(Number(line.unit_price) >= 0)) return `Line ${index + 1}: enter a valid unit price.`
    if (Number(line.discount_percentage) < 0 || Number(line.discount_percentage) > 100) {
      return `Line ${index + 1}: discount must be between 0 and 100%.`
    }
    if (!activeRates.some((rate) => rate.id === line.tax_rate_id)) {
      return `Line ${index + 1}: select an active tax rate.`
    }
  }

  return null
}, [lines, activeRates])

  const saveDraft = useCallback(async (silent = false) => {
    if (!canWrite || savingRef.current) return
    if (proposal && (proposal.status !== "draft" || proposal.is_locked)) return

    const validation = validateLines()
    if (validation) {
      if (!silent) setError(validation)
      return
    }

    savingRef.current = true
    setSaving(true)
    setError(null)

    try {
      let response

      if (proposal) {
        response = await api.put<Proposal>(
          `/api/v1/proposals/${proposal.id}/draft`,
          { line_items: payloadLines() },
        )
      } else if (routeState.customerId && routeState.siteId) {
        response = await api.post<Proposal>("/api/v1/proposals/", {
          customer_id: routeState.customerId,
          site_id: routeState.siteId,
          lead_id: routeState.leadId ?? null,
          line_items: payloadLines(),
        })
      } else {
        return
      }

      setProposal(response.data)
      dirtyRef.current = false
      await loadProposals()

      if (!silent) setSuccess("Draft saved.")
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      savingRef.current = false
      setSaving(false)
    }
  }, [
    canWrite,
    proposal,
    
   
    routeState.customerId,
    routeState.siteId,
    routeState.leadId,
    loadProposals,
    payloadLines,
    validateLines,
  ])

  useEffect(() => {
    if (!isEditable || !isBuilder) return

    const timer = window.setInterval(() => {
      if (dirtyRef.current) void saveDraft(true)
    }, 30000)

    return () => window.clearInterval(timer)
  }, [isEditable, isBuilder, saveDraft])

  async function issueProposal() {
    if (!proposal) {
      setError("Save the proposal draft before issuing it.")
      return
    }

    if (!validityDate) {
      setError("Enter the proposal validity date.")
      return
    }

    setSaving(true)
    setError(null)

    try {
      const response = await api.post<Proposal>(
        `/api/v1/proposals/${proposal.id}/issue`,
        { validity_date: validityDate },
      )
      setProposal(response.data)
      dirtyRef.current = false
      setSuccess("Proposal issued and locked.")
      await loadProposals()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function reviseProposal() {
    if (!proposal) return

    setSaving(true)
    setError(null)

    try {
      const response = await api.post<Proposal>(
        `/api/v1/proposals/${proposal.id}/revise`,
      )

      navigate(`/app/proposals/${response.data.id}`)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function generatePdf() {
    if (!proposal) return

    setSaving(true)
    setError(null)

    try {
      const response = await api.post<PdfResponse>(
        `/api/v1/proposals/${proposal.id}/pdf`,
      )

      window.open(response.data.download_url, "_blank", "noopener,noreferrer")
      setSuccess("PDF generated. The download link is valid for one hour.")
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function recordDecision() {
    if (!proposal) return

    setSaving(true)
    setError(null)

    try {
      const response = await api.post<Proposal>(
        `/api/v1/proposals/${proposal.id}/decision`,
        {
          decision,
          customer_comments: customerComments || null,
        },
      )

      setProposal(response.data)
      setDecisionOpen(false)
      setSuccess(`Customer decision recorded: ${decision}.`)
      await loadProposals()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  const history = useMemo(() => {
    if (!proposal) return []

    const related = proposals.filter(
      (item) =>
        item.customer_id === proposal.customer_id &&
        item.site_id === proposal.site_id,
    )

    return related.sort((a, b) => a.version - b.version)
  }, [proposal, proposals])

  const columns = [
    { key: "version", label: "Proposal" },
    { key: "status", label: "Status" },
    { key: "issue_date", label: "Issue date" },
    { key: "validity_date", label: "Valid until" },
    { key: "total", label: "Total" },
  ]

  const rows = proposals.map((item) => ({
    id: item.id,
    version: (
      <button
        type="button"
        className="font-medium text-primary hover:underline"
        onClick={() => navigate(`/app/proposals/${item.id}`)}
      >
        Proposal v{item.version}
      </button>
    ),
    status: item.status,
    issue_date: item.issue_date ?? "—",
    validity_date: item.validity_date ?? "—",
    total: formatCurrency(item.grand_total, item.currency),
  }))

  if (loading) {
    return <p className="py-8 text-sm text-muted-foreground">Loading proposals...</p>
  }

  if (!isBuilder) {
    return (
      <div className="space-y-6">
        <PageHeader
          title="Proposals"
          description="View proposal drafts, issued versions and customer decisions."
        actions={<CsvExportButton resource="proposals" />}
        />

        {error && <ErrorBanner message={error} />}

        {proposals.length === 0 ? (
          <EmptyState
            title="No proposals yet"
            description="Create a proposal from a customer site."
          />
        ) : (
          <DataTable columns={columns} rows={rows} rowKey="id" />
        )}
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={proposal ? `Proposal v${proposal.version}` : "New Proposal"}
        description="Prepare and manage the customer proposal."
      />

      {error && <ErrorBanner message={error} />}
      {success && (
        <p role="status" className="rounded-md border border-green-300 bg-green-50 p-3 text-sm text-green-800">
          {success}
        </p>
      )}

      <section className="rounded-lg border bg-card p-4">
        <h2 className="font-semibold">{customer?.name ?? "Customer"}</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {site?.address ?? "Site address"}
        </p>
        <p className="mt-1 text-xs text-muted-foreground">
          {customer?.email ?? ""}
        </p>
        {proposal && (
          <p className="mt-2 text-sm">
            Status: <strong className="capitalize">{proposal.status}</strong>
            {" · "}
            Currency: {proposal.currency}
          </p>
        )}
      </section>

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1.7fr)_minmax(300px,1fr)]">
        <section className="min-w-0 space-y-4">
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-lg font-semibold">Proposal line items</h2>
            {isEditable && (
              <button
                type="button"
                onClick={addLine}
                className="rounded-md border px-3 py-2 text-sm"
              >
                Add line item
              </button>
            )}
          </div>

          {lines.map((line, index) => {
            const rate = activeRates.find((item) => item.id === line.tax_rate_id)
            const amount = calculateLine(line, rate)

            return (
              <article key={index} className="space-y-3 rounded-lg border bg-card p-4">
                <div className="flex items-center justify-between">
                  <h3 className="font-medium">Item {index + 1}</h3>
                  {isEditable && lines.length > 1 && (
                    <button
                      type="button"
                      onClick={() => removeLine(index)}
                      className="text-sm text-destructive hover:underline"
                    >
                      Remove
                    </button>
                  )}
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="sm:col-span-2 text-sm">
                    Description
                    <input
                      value={line.description}
                      disabled={!isEditable}
                      onChange={(event) => updateLine(index, "description", event.target.value)}
                      className="mt-1 w-full rounded-md border bg-background px-3 py-2"
                    />
                  </label>

                  <label className="text-sm">
                    Make / Model
                    <input
                      value={line.make_model}
                      disabled={!isEditable}
                      onChange={(event) => updateLine(index, "make_model", event.target.value)}
                      className="mt-1 w-full rounded-md border bg-background px-3 py-2"
                    />
                  </label>

                  <label className="text-sm">
                    Unit
                    <input
                      value={line.unit}
                      disabled={!isEditable}
                      onChange={(event) => updateLine(index, "unit", event.target.value)}
                      className="mt-1 w-full rounded-md border bg-background px-3 py-2"
                    />
                  </label>

                  <label className="text-sm">
                    Quantity
                    <input
                      type="number"
                      min="0.001"
                      step="0.001"
                      value={line.quantity}
                      disabled={!isEditable}
                      onChange={(event) => updateLine(index, "quantity", event.target.value)}
                      className="mt-1 w-full rounded-md border bg-background px-3 py-2"
                    />
                  </label>

                  <label className="text-sm">
                    Unit price (INR)
                    <input
                      type="number"
                      min="0"
                      step="0.01"
                      value={line.unit_price}
                      disabled={!isEditable}
                      onChange={(event) => updateLine(index, "unit_price", event.target.value)}
                      className="mt-1 w-full rounded-md border bg-background px-3 py-2"
                    />
                  </label>

                  <label className="text-sm">
                    Discount (%)
                    <input
                      type="number"
                      min="0"
                      max="100"
                      step="0.01"
                      value={line.discount_percentage}
                      disabled={!isEditable}
                      onChange={(event) => updateLine(index, "discount_percentage", event.target.value)}
                      className="mt-1 w-full rounded-md border bg-background px-3 py-2"
                    />
                  </label>

                  <label className="text-sm">
                    Tax rate
                    <select
                      value={line.tax_rate_id}
                      disabled={!isEditable}
                      onChange={(event) => updateLine(index, "tax_rate_id", event.target.value)}
                      className="mt-1 w-full rounded-md border bg-background px-3 py-2"
                    >
                      <option value="">Select tax rate</option>
                      {activeRates.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.name} ({item.percentage}%)
                        </option>
                      ))}
                    </select>
                  </label>
                </div>

                <div className="rounded-md bg-muted p-3 text-sm">
                  <div className="flex justify-between">
                    <span>Gross amount</span>
                    <span>{formatCurrency(amount.gross)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Discount</span>
                    <span>{formatCurrency(amount.discount)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Tax ({rate?.percentage ?? 0}%)</span>
                    <span>{formatCurrency(amount.tax)}</span>
                  </div>
                  <div className="mt-2 flex justify-between border-t pt-2 font-semibold">
                    <span>Line total</span>
                    <span>{formatCurrency(amount.total)}</span>
                  </div>
                </div>
              </article>
            )
          })}
        </section>

        <aside className="space-y-4 rounded-lg border bg-card p-4 xl:sticky xl:top-6">
          <h2 className="text-lg font-semibold">Pricing summary</h2>

          <div className="space-y-3 text-sm">
            <div className="flex justify-between">
              <span>Subtotal</span>
              <span>{formatCurrency(proposal?.subtotal ?? totals.subtotal)}</span>
            </div>
            <div className="flex justify-between">
              <span>Discount</span>
              <span>{formatCurrency(proposal?.discount_total ?? totals.discount)}</span>
            </div>
            <div className="flex justify-between">
              <span>Tax</span>
              <span>{formatCurrency(proposal?.tax_total ?? totals.tax)}</span>
            </div>
            <div className="flex justify-between border-t pt-3 text-base font-semibold">
              <span>Grand total</span>
              <span>{formatCurrency(proposal?.grand_total ?? totals.grand)}</span>
            </div>
          </div>

          {isEditable && (
            <>
              <button
                type="button"
                disabled={saving}
                onClick={() => void saveDraft(false)}
                className="w-full rounded-md border px-3 py-2 text-sm disabled:opacity-50"
              >
                {saving ? "Saving..." : "Save draft"}
              </button>

              <label className="block text-sm">
                Validity date
                <input
                  type="date"
                  value={validityDate}
                  min={new Date().toISOString().slice(0, 10)}
                  onChange={(event) => setValidityDate(event.target.value)}
                  className="mt-1 w-full rounded-md border bg-background px-3 py-2"
                />
              </label>

              <button
                type="button"
                disabled={saving || !proposal}
                onClick={() => void issueProposal()}
                className="w-full rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground disabled:opacity-50"
              >
                Issue proposal
              </button>
            </>
          )}

          {proposal && (
            <>
              <button
                type="button"
                disabled={saving}
                onClick={() => void generatePdf()}
                className="w-full rounded-md border px-3 py-2 text-sm disabled:opacity-50"
              >
                Generate PDF
              </button>

              {proposal.status === "issued" && canWrite && (
                <>
                  <button
                    type="button"
                    onClick={() => setDecisionOpen(true)}
                    className="w-full rounded-md border px-3 py-2 text-sm"
                  >
                    Record customer decision
                  </button>
                  <button
                    type="button"
                    disabled={saving}
                    onClick={() => void reviseProposal()}
                    className="w-full rounded-md border px-3 py-2 text-sm disabled:opacity-50"
                  >
                    Create revision
                  </button>
                </>
              )}

              <button
                type="button"
                onClick={() => setHistoryOpen(true)}
                className="w-full rounded-md border px-3 py-2 text-sm"
              >
                Version history
              </button>
            </>
          )}

          <p className="text-xs text-muted-foreground">
            Draft changes are automatically saved every 30 seconds.
          </p>
        </aside>
      </div>

      {decisionOpen && proposal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <section className="w-full max-w-lg space-y-4 rounded-xl border bg-background p-6 shadow-xl">
            <h2 className="text-lg font-semibold">Record customer decision</h2>

            <label className="block text-sm">
              Decision
              <select
                value={decision}
                onChange={(event) => setDecision(event.target.value as "accepted" | "rejected")}
                className="mt-1 w-full rounded-md border bg-background px-3 py-2"
              >
                <option value="accepted">Accepted</option>
                <option value="rejected">Rejected</option>
              </select>
            </label>

            <label className="block text-sm">
              Customer comments
              <textarea
                rows={3}
                value={customerComments}
                onChange={(event) => setCustomerComments(event.target.value)}
                className="mt-1 w-full rounded-md border bg-background px-3 py-2"
              />
            </label>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDecisionOpen(false)}
                className="rounded-md border px-3 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={() => void recordDecision()}
                className="rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground"
              >
                Record decision
              </button>
            </div>
          </section>
        </div>
      )}

      {historyOpen && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/50">
          <section className="h-full w-full max-w-lg overflow-y-auto bg-background p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold">Version history</h2>
              <button
                type="button"
                onClick={() => setHistoryOpen(false)}
                className="rounded-md border px-3 py-2 text-sm"
              >
                Close
              </button>
            </div>

            <div className="mt-5 space-y-3">
              {history.length === 0 ? (
                <EmptyState
                  title="No version history"
                  description="No related proposal versions were found."
                />
              ) : (
                history.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setHistoryOpen(false)
                      navigate(`/app/proposals/${item.id}`)
                    }}
                    className="block w-full rounded-lg border p-4 text-left hover:bg-accent"
                  >
                    <p className="font-medium">Version {item.version}</p>
                    <p className="mt-1 text-sm capitalize text-muted-foreground">
                      {item.status}
                    </p>
                    <p className="mt-1 text-sm">
                      {formatCurrency(item.grand_total, item.currency)}
                    </p>
                  </button>
                ))
              )}
            </div>
          </section>
        </div>
      )}
    </div>
  )
}
