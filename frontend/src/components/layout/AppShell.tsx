
import { useState } from "react"
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom"

import { useAuth } from "@/contexts/useAuth"
import { useTenant } from "@/contexts/useTenant"
import { PageSkeleton } from "@/components/shared/PageSkeleton"

export function AppShell() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const { tenant, loading, error } = useTenant()
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  async function handleLogout() {
    await logout()
    navigate("/login", { replace: true })
  }

  if (loading) {
    return (
      <main className="min-h-screen bg-background p-6">
        <PageSkeleton />
      </main>
    )
  }

  if (error) {
    return (
      <main className="flex min-h-screen items-center justify-center p-6">
        <div role="alert" className="max-w-md rounded-lg border p-6">
          <h1 className="text-lg font-semibold">Unable to load workspace</h1>
          <p className="mt-2 text-sm text-muted-foreground">{error}</p>
        </div>
      </main>
    )
  }

  const navigationItems = [
    { to: "/", label: "Workspace", shortLabel: "W", end: true },
    ...(user?.role === "platform_admin"
      ? [{ to: "/admin/tenants", label: "Tenant Management", shortLabel: "T", end: false }]
      : []),
    ...(user?.role === "tenant_admin"
      ? [
          { to: "/admin/team", label: "Team Management", shortLabel: "U", end: false },
          { to: "/settings", label: "Settings", shortLabel: "S", end: false },
        ]
      : []),
    ...(["tenant_admin", "sales", "read_only"].includes(user?.role ?? "")
      ? [
          { to: "/leads", label: "Leads", shortLabel: "L", end: false },
          { to: "/customers", label: "Customers", shortLabel: "C", end: false },
          { to: "/proposals", label: "Proposals", shortLabel: "P", end: false },
        ]
      : []),
    ...(["tenant_admin", "project_manager", "read_only"].includes(user?.role ?? "")
      ? [
          { to: "/projects", label: "Projects", shortLabel: "J", end: false },
        ]
      : []),
    ...(["tenant_admin", "project_manager", "read_only", "sales"].includes(user?.role ?? "")
      ? [
          { to: "/inventory", label: "Inventory", shortLabel: "I", end: false },
        ]
      : []),
    ...(["tenant_admin", "project_manager", "survey_engineer"].includes(user?.role ?? "")
      ? [
          { to: "/surveys", label: "Surveys", shortLabel: "V", end: false },
        ]
      : []),
  ]

  return (
    <div className="flex min-h-screen bg-background">
      <aside
        className={`flex shrink-0 flex-col border-r bg-card transition-all ${
          sidebarCollapsed ? "w-16" : "w-60"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b px-4">
          {!sidebarCollapsed && (
            <Link to="/" className="text-lg font-bold tracking-tight">
              Solar360
            </Link>
          )}
          <button
            type="button"
            onClick={() => setSidebarCollapsed((value) => !value)}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="rounded-md border px-2 py-1 text-sm hover:bg-accent"
          >
            {sidebarCollapsed ? "→" : "←"}
          </button>
        </div>

        <nav aria-label="Main navigation" className="flex-1 space-y-1 p-3">
          {navigationItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `block rounded-md px-3 py-2 text-sm ${
                  isActive
                    ? "bg-accent font-medium text-accent-foreground"
                    : "text-muted-foreground hover:bg-accent"
                }`
              }
            >
              {sidebarCollapsed ? item.shortLabel : item.label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex min-h-16 items-center justify-between gap-4 border-b px-6 py-3">
          <span className="font-semibold">Workspace</span>

          <div className="flex items-center gap-4">
            <div className="text-right">
              <p className="text-sm font-medium">
                {tenant?.name ?? "Tenant"}
              </p>
              <p className="text-xs text-muted-foreground">
                {user?.email ?? ""}
              </p>
            </div>

            <button
              type="button"
              onClick={() => void handleLogout()}
              className="rounded-md border px-3 py-2 text-sm hover:bg-accent"
            >
              Sign out
            </button>
          </div>
        </header>

        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

