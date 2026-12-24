import { useCallback, useEffect, useState } from "react"
import axios from "axios"

import { api } from "@/lib/api"
import { PageHeader } from "@/components/shared/PageHeader"
import { DataTable } from "@/components/shared/DataTable"
import { StatusBadge } from "@/components/shared/StatusBadge"
import { EmptyState } from "@/components/shared/EmptyState"
import { ErrorBanner } from "@/components/shared/ErrorBanner"

interface TaxRate {
  id: string
  name: string
  percentage: string
  is_active: boolean
}

interface TaxRateForm {
  name: string
  percentage: string
}

function getErrorMessage(error: unknown): string {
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

export default function TenantSettingsPage() {
  const [taxRates, setTaxRates] = useState<TaxRate[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [editingRate, setEditingRate] = useState<TaxRate | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [form, setForm] = useState<TaxRateForm>({
    name: "",
    percentage: "",
  })

  const loadTaxRates = useCallback(async () => {
    try {
      const response = await api.get<TaxRate[]>(
        "/api/v1/proposals/tax-rates",
      )
      setTaxRates(response.data)
    } catch (cause) {
      setError(getErrorMessage(cause))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let cancelled = false

    api.get<TaxRate[]>("/api/v1/proposals/tax-rates")
      .then((response) => {
        if (!cancelled) setTaxRates(response.data)
      })
      .catch((cause: unknown) => {
        if (!cancelled) setError(getErrorMessage(cause))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [])

  function openCreateForm() {
    setEditingRate(null)
    setForm({ name: "", percentage: "" })
    setFormOpen(true)
  }

  function openEditForm(rate: TaxRate) {
    setEditingRate(rate)
    setForm({
      name: rate.name,
      percentage: String(rate.percentage),
    })
    setFormOpen(true)
  }

  async function saveTaxRate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setError(null)

    try {
      const payload = {
        name: form.name.trim(),
        percentage: form.percentage,
      }

      if (editingRate) {
        await api.patch(
          `/api/v1/proposals/tax-rates/${editingRate.id}`,
          payload,
        )
      } else {
        await api.post("/api/v1/proposals/tax-rates", payload)
      }

      setFormOpen(false)
      setEditingRate(null)
      await loadTaxRates()
    } catch (cause) {
      setError(getErrorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function deactivateTaxRate(rate: TaxRate) {
    if (!window.confirm(`Deactivate the tax rate "${rate.name}"?`)) {
      return
    }

    setSaving(true)
    setError(null)

    try {
      await api.patch(
        `/api/v1/proposals/tax-rates/${rate.id}`,
        { is_active: false },
      )
      await loadTaxRates()
    } catch (cause) {
      setError(getErrorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  const columns = [
    { key: "name", label: "Tax rate" },
    { key: "percentage", label: "Percentage" },
    { key: "status", label: "Status" },
    { key: "actions", label: "Actions" },
  ]

  const rows = taxRates.map((rate) => ({
    id: rate.id,
    name: rate.name,
    percentage: `${rate.percentage}%`,
    status: (
      <StatusBadge
        status={rate.is_active ? "success" : "neutral"}
        label={rate.is_active ? "Active" : "Deactivated"}
      />
    ),
    actions: (
      <div className="flex gap-2">
        <button
          type="button"
          disabled={saving}
          onClick={() => openEditForm(rate)}
          className="rounded-md border px-3 py-1.5 text-sm hover:bg-accent disabled:opacity-50"
        >
          Edit
        </button>
        {rate.is_active && (
          <button
            type="button"
            disabled={saving}
            onClick={() => void deactivateTaxRate(rate)}
            className="rounded-md border px-3 py-1.5 text-sm text-destructive hover:bg-accent disabled:opacity-50"
          >
            Deactivate
          </button>
        )}
      </div>
    ),
  }))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Manage tenant-level proposal settings."
      />

      {error && (
        <ErrorBanner
          message={error}
          onDismiss={() => setError(null)}
        />
      )}

      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">Tax Rates</h2>
            <p className="text-sm text-muted-foreground">
              Configure the tax rates available when creating proposals.
            </p>
          </div>

          <button
            type="button"
            onClick={openCreateForm}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90"
          >
            Add Tax Rate
          </button>
        </div>

        {loading ? (
          <p className="py-8 text-sm text-muted-foreground">
            Loading tax rates...
          </p>
        ) : taxRates.length === 0 ? (
          <EmptyState
            title="No tax rates configured"
            description="Add a tax rate to make it available for proposal line items."
            action={
              <button
                type="button"
                onClick={openCreateForm}
                className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground"
              >
                Add Tax Rate
              </button>
            }
          />
        ) : (
          <DataTable columns={columns} rows={rows} rowKey="id" />
        )}
      </section>

      {formOpen && (
        <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/50 p-4">
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="tax-rate-title"
            className="w-full max-w-lg rounded-xl border border-gray-200 bg-white p-6 text-gray-900 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <h2 id="tax-rate-title" className="text-lg font-semibold">
                {editingRate ? "Edit Tax Rate" : "Add Tax Rate"}
              </h2>

              <button
                type="button"
                onClick={() => setFormOpen(false)}
                aria-label="Close tax rate dialog"
                className="rounded-md px-2 py-1 hover:bg-gray-100"
              >
                ✕
              </button>
            </div>

            <form onSubmit={(event) => void saveTaxRate(event)} className="mt-5 space-y-4">
              <div>
                <label
                  htmlFor="tax-rate-name"
                  className="mb-1 block text-sm font-medium"
                >
                  Tax rate name
                </label>
                <input
                  id="tax-rate-name"
                  type="text"
                  required
                  maxLength={100}
                  value={form.name}
                  onChange={(event) =>
                    setForm((current) => ({
                      ...current,
                      name: event.target.value,
                    }))
                  }
                  className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label
                  htmlFor="tax-rate-percentage"
                  className="mb-1 block text-sm font-medium"
                >
                  Percentage
                </label>
                <input
                  id="tax-rate-percentage"
                  type="number"
                  required
                  min="0"
                  max="100"
                  step="0.01"
                  value={form.percentage}
                  onChange={(event) =>
                    setForm((current) => ({
                      ...current,
                      percentage: event.target.value,
                    }))
                  }
                  className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setFormOpen(false)}
                  disabled={saving}
                  className="rounded-md border px-4 py-2 text-sm hover:bg-gray-100"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
                >
                  {saving ? "Saving..." : "Save"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
    </div>
  )
}
