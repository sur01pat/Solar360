import { useCallback, useEffect, useState } from "react"
import axios from "axios"

import { api } from "@/lib/api"
import { PageHeader } from "@/components/shared/PageHeader"
import { DataTable } from "@/components/shared/DataTable"
import { StatusBadge } from "@/components/shared/StatusBadge"
import { ConfirmDialog } from "@/components/shared/ConfirmDialog"
import { ErrorBanner } from "@/components/shared/ErrorBanner"
import { EmptyState } from "@/components/shared/EmptyState"

interface Tenant {
  id: string
  name: string
  slug: string
  status: string
  plan: string
  settings: Record<string, unknown>
}

function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    return error.response?.data?.detail ?? "The request could not be completed."
  }
  return "An unexpected error occurred."
}

export default function TenantManagementPage() {
  const [tenants, setTenants] = useState<Tenant[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const [suspendTarget, setSuspendTarget] = useState<Tenant | null>(null)

  const [name, setName] = useState("")
  const [slug, setSlug] = useState("")
  const [plan, setPlan] = useState("starter")

const loadTenants = useCallback(async () => {
  try {
      const response = await api.get<Tenant[]>("/api/v1/admin/tenants/")
      setTenants(response.data)
    } catch (cause) {
      setError(getErrorMessage(cause))
    } finally {
      setLoading(false)
    }
  }, [])

useEffect(() => {
  let cancelled = false

  api.get<Tenant[]>("/api/v1/admin/tenants/")
    .then((response) => {
      if (!cancelled) setTenants(response.data)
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

  async function createTenant(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setError(null)

    try {
      await api.post("/api/v1/admin/tenants/", {
        name: name.trim(),
        slug: slug.trim().toLowerCase(),
        status: "active",
        plan,
        settings: {},
      })
      setName("")
      setSlug("")
      setPlan("starter")
      setShowCreate(false)
      await loadTenants()
    } catch (cause) {
      setError(getErrorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function suspendTenant() {
    if (!suspendTarget) return

    setSaving(true)
    setError(null)
    try {
      await api.patch(`/api/v1/admin/tenants/${suspendTarget.id}`, {
        status: "suspended",
      })
      setSuspendTarget(null)
      await loadTenants()
    } catch (cause) {
      setError(getErrorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  const rows = tenants.map((tenant) => ({
    id: tenant.id,
    name: (
      <div>
        <p className="font-medium">{tenant.name}</p>
        <p className="text-xs text-muted-foreground">{tenant.slug}</p>
      </div>
    ),
    plan: <span className="capitalize">{tenant.plan}</span>,
    status: (
      <StatusBadge
        status={tenant.status === "active" ? "success" : "warning"}
        label={tenant.status}
      />
    ),
    action:
      tenant.status === "active" ? (
        <button
          type="button"
          onClick={() => setSuspendTarget(tenant)}
          className="rounded-md border px-3 py-1.5 text-xs font-medium hover:bg-accent"
        >
          Suspend
        </button>
      ) : (
        <span className="text-xs text-muted-foreground">Suspended</span>
      ),
  }))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Tenant Management"
        description="Create and manage Solar360 customer workspaces."
        actions={
          <button
            type="button"
            onClick={() => setShowCreate(true)}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90"
          >
            Create Tenant
          </button>
        }
      />

      {error && <ErrorBanner message={error} />}

      <section className="rounded-lg border bg-card p-5">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="font-semibold">Tenants</h2>
          <span className="text-sm text-muted-foreground">
            {tenants.length} total
          </span>
        </div>

        {loading ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            Loading tenants...
          </p>
        ) : tenants.length === 0 ? (
          <EmptyState
            title="No tenants yet"
            description="Create the first tenant to get started."
          />
        ) : (
          <DataTable
            columns={[
              { key: "name", label: "Tenant" },
              { key: "plan", label: "Plan" },
              { key: "status", label: "Status" },
              { key: "action", label: "Actions" },
            ]}
            rows={rows}
            rowKey="id"
          />
        )}
      </section>

      {showCreate && (
        <div className="fixed inset-0 z-40 flex justify-end bg-black/30">
          <button
            type="button"
            aria-label="Close create tenant panel"
            className="absolute inset-0 cursor-default"
            onClick={() => setShowCreate(false)}
          />
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="create-tenant-title"
            className="relative z-10 h-full w-full max-w-md overflow-y-auto border-l border-gray-200 bg-white p-6 text-gray-900 shadow-xl"
          >
            <div className="mb-6 flex items-center justify-between">
              <h2 id="create-tenant-title" className="text-lg font-semibold">
                Create Tenant
              </h2>
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className="rounded-md border px-3 py-1.5 text-sm"
              >
                Close
              </button>
            </div>

            <form onSubmit={(event) => void createTenant(event)} className="space-y-5">
              <div>
                <label htmlFor="tenant-name" className="mb-1 block text-sm font-medium">
                  Tenant name
                </label>
                <input
                  id="tenant-name"
                  required
                  maxLength={255}
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900 placeholder:text-gray-400"
                  placeholder="Example Solar Company"
                />
              </div>

              <div>
                <label htmlFor="tenant-slug" className="mb-1 block text-sm font-medium">
                  Tenant slug
                </label>
                <input
                  id="tenant-slug"
                  required
                  maxLength={100}
                  pattern="[a-z0-9]+(-[a-z0-9]+)*"
                  value={slug}
                  onChange={(event) =>
                    setSlug(event.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ""))
                  }
                  className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900 placeholder:text-gray-400"
                  placeholder="example-solar"
                />
                <p className="mt-1 text-xs text-muted-foreground">
                  Lowercase letters, numbers and hyphens only.
                </p>
              </div>

              <div>
                <label htmlFor="tenant-plan" className="mb-1 block text-sm font-medium">
                  Plan
                </label>
                <select
                  id="tenant-plan"
                  value={plan}
                  onChange={(event) => setPlan(event.target.value)}
                  className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                >
                  <option value="starter">Starter</option>
                  <option value="professional">Professional</option>
                  <option value="enterprise">Enterprise</option>
                </select>
              </div>

              <div className="flex justify-end gap-3 border-t pt-5">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="rounded-md border px-4 py-2 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
                >
                  {saving ? "Creating..." : "Create Tenant"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(suspendTarget)}
        title="Suspend tenant?"
        description={`Are you sure you want to suspend ${suspendTarget?.name ?? "this tenant"}?`}
        confirmLabel={saving ? "Suspending..." : "Suspend Tenant"}
        onCancel={() => setSuspendTarget(null)}
        onConfirm={() => void suspendTenant()}
      />
    </div>
  )
}
