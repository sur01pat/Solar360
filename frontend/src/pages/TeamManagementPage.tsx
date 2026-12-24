import { useCallback, useEffect, useMemo, useState } from "react"
import axios from "axios"

import { api } from "@/lib/api"
import { PageHeader } from "@/components/shared/PageHeader"
import { DataTable } from "@/components/shared/DataTable"
import { StatusBadge } from "@/components/shared/StatusBadge"
import { EmptyState } from "@/components/shared/EmptyState"
import { ErrorBanner } from "@/components/shared/ErrorBanner"
import { ConfirmDialog } from "@/components/shared/ConfirmDialog"

type TenantRole =
  | "tenant_admin"
  | "sales"
  | "survey_engineer"
  | "design_engineer"
  | "procurement"
  | "project_manager"
  | "technician"
  | "read_only"

interface TeamUser {
  id: string
  email: string
  role: TenantRole
  is_active: boolean
}

type Tab = "active" | "deactivated"

const roleDescriptions: Record<TenantRole, string> = {
  tenant_admin: "Full access within the tenant, including user management.",
  sales: "Leads, customers and proposals.",
  survey_engineer: "Surveys, both online and offline.",
  design_engineer: "Design records and Bill of Materials (BoM).",
  procurement: "Inventory catalogue, stock movements and allocations.",
  project_manager:
    "Projects, milestones and tasks; approves surveys, designs and commissioning.",
  technician: "Installation checklists and work orders.",
  read_only: "Read access to all tenant data; no write permissions.",
}

const roleLabels: Record<TenantRole, string> = {
  tenant_admin: "Tenant Admin",
  sales: "Sales",
  survey_engineer: "Survey Engineer",
  design_engineer: "Design Engineer",
  procurement: "Procurement",
  project_manager: "Project Manager",
  technician: "Technician",
  read_only: "Read Only",
}

const roles = Object.keys(roleLabels) as TenantRole[]

function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === "string") return detail
    if (detail) return JSON.stringify(detail)
    return error.message
  }
  return error instanceof Error ? error.message : "An unexpected error occurred."
}

export default function TeamManagementPage() {
  const [users, setUsers] = useState<TeamUser[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [tab, setTab] = useState<Tab>("active")

  const [inviteOpen, setInviteOpen] = useState(false)
  const [email, setEmail] = useState("")
  const [role, setRole] = useState<TenantRole>("sales")

  const [pendingAction, setPendingAction] = useState<{
    user: TeamUser
    action: "activate" | "deactivate"
  } | null>(null)

  const loadUsers = useCallback(async () => {
  try {
      const response = await api.get<TeamUser[]>("/api/v1/users/")
      setUsers(response.data)
    } catch (cause) {
      setError(getErrorMessage(cause))
    } finally {
      setLoading(false)
    }
  }, [])

useEffect(() => {
  let cancelled = false

  api.get<TeamUser[]>("/api/v1/users/")
    .then((response) => {
      if (!cancelled) setUsers(response.data)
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

  const visibleUsers = useMemo(
    () => users.filter((user) => user.is_active === (tab === "active")),
    [users, tab],
  )

  async function inviteUser(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setError(null)

    try {
      await api.post("/api/v1/users/", {
        email: email.trim(),
        role,
      })
      setEmail("")
      setRole("sales")
      setInviteOpen(false)
      await loadUsers()
      setTab("active")
    } catch (cause) {
      setError(getErrorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function updateRole(user: TeamUser, newRole: TenantRole) {
    if (user.role === newRole) return

    setSaving(true)
    setError(null)
    try {
      await api.patch(`/api/v1/users/${user.id}/role`, {
        role: newRole,
      })
      await loadUsers()
    } catch (cause) {
      setError(getErrorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function updateStatus() {
    if (!pendingAction) return

    const { user, action } = pendingAction
    setSaving(true)
    setError(null)

    try {
      await api.patch(
        `/api/v1/users/${user.id}/status`,
        undefined,
        { params: { is_active: action === "activate" } },
      )
      setPendingAction(null)
      await loadUsers()
    } catch (cause) {
      setError(getErrorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  const columns = [
    { key: "email", label: "Email" },
    { key: "role", label: "Role" },
    { key: "status", label: "Status" },
    { key: "action", label: "Action" },
  ]

  const rows = visibleUsers.map((user) => ({
    id: user.id,
    email: user.email,
    role: (
      <select
        aria-label={`Role for ${user.email}`}
        value={user.role}
        disabled={saving || !user.is_active}
        onChange={(event) =>
          void updateRole(user, event.target.value as TenantRole)
        }
        className="rounded-md border bg-background px-2 py-1"
      >
        {roles.map((item) => (
          <option key={item} value={item}>
            {roleLabels[item]}
          </option>
        ))}
      </select>
    ),
    status: (
      <StatusBadge
        status={user.is_active ? "success" : "neutral"}
        label={user.is_active ? "Active" : "Deactivated"}
      />
    ),
    action: (
      <button
        type="button"
        disabled={saving}
        onClick={() =>
          setPendingAction({
            user,
            action: user.is_active ? "deactivate" : "activate",
          })
        }
        className="rounded-md border px-3 py-1.5 text-sm hover:bg-accent disabled:opacity-50"
      >
        {user.is_active ? "Deactivate" : "Activate"}
      </button>
    ),
  }))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Team Management"
        description="Invite and manage users and their roles within your tenant."
        actions={
          <button
            type="button"
            onClick={() => setInviteOpen(true)}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90"
          >
            Invite User
          </button>
        }
      />

      {error && (
        <ErrorBanner message={error} onDismiss={() => setError(null)} />
      )}

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Team members</h2>

        <div className="flex gap-2 border-b">
          <button
            type="button"
            onClick={() => setTab("active")}
            aria-pressed={tab === "active"}
            className={`px-4 py-2 text-sm ${
              tab === "active"
                ? "border-b-2 border-primary font-semibold"
                : "text-muted-foreground"
            }`}
          >
            Active ({users.filter((user) => user.is_active).length})
          </button>
          <button
            type="button"
            onClick={() => setTab("deactivated")}
            aria-pressed={tab === "deactivated"}
            className={`px-4 py-2 text-sm ${
              tab === "deactivated"
                ? "border-b-2 border-primary font-semibold"
                : "text-muted-foreground"
            }`}
          >
            Deactivated ({users.filter((user) => !user.is_active).length})
          </button>
        </div>

        {loading ? (
          <p className="py-8 text-sm text-muted-foreground">
            Loading team members...
          </p>
        ) : visibleUsers.length === 0 ? (
          <EmptyState
            title={tab === "active" ? "No active team members" : "No deactivated users"}
            description={
              tab === "active"
                ? "Invite a team member to get started."
                : "There are no deactivated users."
            }
            action={
              tab === "active" ? (
                <button
                  type="button"
                  onClick={() => setInviteOpen(true)}
                  className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground"
                >
                  Invite User
                </button>
              ) : undefined
            }
          />
        ) : (
          <DataTable columns={columns} rows={rows} rowKey="id" />
        )}
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Role descriptions</h2>
        <div className="grid gap-3 md:grid-cols-2">
          {roles.map((item) => (
            <div key={item} className="rounded-lg border p-4">
              <h3 className="text-sm font-semibold">{roleLabels[item]}</h3>
              <p className="mt-1 text-sm text-muted-foreground">
                {roleDescriptions[item]}
              </p>
            </div>
          ))}
        </div>
      </section>

      {inviteOpen && (
        <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/50 p-4">
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="invite-user-title"
            className="w-full max-w-lg rounded-xl border border-gray-200 bg-white p-6 text-gray-900 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <h2 id="invite-user-title" className="text-lg font-semibold">
                Invite team member
              </h2>
              <button
                type="button"
                onClick={() => setInviteOpen(false)}
                aria-label="Close invite dialog"
                className="rounded-md px-2 py-1 hover:bg-accent"
              >
                ✕
              </button>
            </div>

            <form onSubmit={(event) => void inviteUser(event)} className="mt-5 space-y-4">
              <div>
                <label htmlFor="invite-email" className="mb-1 block text-sm font-medium">
                  Email address
                </label>
                <input
                  id="invite-email"
                  type="email"
                  required
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="name@company.com"
                  className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900"
                />
              </div>

              <div>
                <label htmlFor="invite-role" className="mb-1 block text-sm font-medium">
                  Role
                </label>
                <select
                  id="invite-role"
                  value={role}
                  onChange={(event) => setRole(event.target.value as TenantRole)}
                  className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900"
                >
                  {roles.map((item) => (
                    <option key={item} value={item}>
                      {roleLabels[item]}
                    </option>
                  ))}
                </select>
                <p className="mt-2 text-xs text-gray-600">
                  {roleDescriptions[role]}
                </p>
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setInviteOpen(false)}
                  disabled={saving}
                  className="rounded-md border px-4 py-2 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving || !email.trim()}
                  className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
                >
                  {saving ? "Sending..." : "Send invitation"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}

      <ConfirmDialog
        open={pendingAction !== null}
        title={
          pendingAction?.action === "deactivate"
            ? "Deactivate user?"
            : "Activate user?"
        }
        description={
          pendingAction
            ? `${pendingAction.user.email} will ${
                pendingAction.action === "deactivate"
                  ? "lose access to"
                  : "regain access to"
              } Solar360.`
            : ""
        }
        confirmLabel={
          pendingAction?.action === "deactivate" ? "Deactivate" : "Activate"
        }
        onCancel={() => setPendingAction(null)}
        onConfirm={() => void updateStatus()}
      />
    </div>
  )
}
