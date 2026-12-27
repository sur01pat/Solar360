
import { useEffect, useState } from "react"
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom"

import { useAuth } from "@/contexts/useAuth"
import { useTenant } from "@/contexts/useTenant"
import { PageSkeleton } from "@/components/shared/PageSkeleton"
import { api } from "@/lib/api"

interface SearchResult {
  type: string
  id: string
  title: string
  description: string
  url: string
}

interface SearchResponse {
  query: string
  total: number
  results: SearchResult[]
}

export function AppShell() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [searchQuery, setSearchQuery] = useState("")
  const [searchResults, setSearchResults] = useState<SearchResult[]>([])
  const [searchLoading, setSearchLoading] = useState(false)
  const [searchError, setSearchError] = useState("")
  const [searchOpen, setSearchOpen] = useState(false)
  const { tenant, loading, error } = useTenant()
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const searchEnabled = [
    "tenant_admin",
    "sales",
    "project_manager",
    "read_only",
  ].includes(user?.role ?? "")

  useEffect(() => {
    const query = searchQuery.trim()

    if (!searchEnabled || query.length < 2) {
      setSearchResults([])
      setSearchError("")
      setSearchLoading(false)
      return
    }

    let active = true

    const timer = window.setTimeout(async () => {
      setSearchLoading(true)
      setSearchError("")

      try {
        const response = await api.get<SearchResponse>(
          "/api/v1/search",
          { params: { q: query, limit: 8 } },
        )

        if (active) {
          setSearchResults(response.data.results)
        }
      } catch {
        if (active) {
          setSearchResults([])
          setSearchError("Search is temporarily unavailable.")
        }
      } finally {
        if (active) {
          setSearchLoading(false)
        }
      }
    }, 300)

    return () => {
      active = false
      window.clearTimeout(timer)
    }
  }, [searchQuery, searchEnabled])

  function openSearchResult(result: SearchResult) {
    const rawDestination =
      result.type === "material" ? "/inventory" : result.url
    const destination = rawDestination.startsWith("/app")
      ? rawDestination
      : `/app${rawDestination.startsWith("/") ? "" : "/"}${rawDestination}`

    setSearchOpen(false)
    setSearchQuery("")
    setSearchResults([])
    navigate(destination)
  }


  async function handleLogout() {
    try {
      await logout()
    } catch {
      // AuthContext clears local application state in its finally block.
    } finally {
      navigate("/", { replace: true })
    }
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
    { to: "/app", label: "Workspace", shortLabel: "W", end: true },
    ...(user?.role === "platform_admin"
      ? [{ to: "/app/admin/tenants", label: "Tenant Management", shortLabel: "T", end: false }]
      : []),
    ...(user?.role === "tenant_admin"
      ? [
          { to: "/app/admin/team", label: "Team Management", shortLabel: "U", end: false },
          { to: "/app/settings", label: "Settings", shortLabel: "S", end: false },
        ]
      : []),
    ...(["tenant_admin", "sales", "read_only"].includes(user?.role ?? "")
      ? [
          { to: "/app/leads", label: "Leads", shortLabel: "L", end: false },
          { to: "/app/customers", label: "Customers", shortLabel: "C", end: false },
          { to: "/app/proposals", label: "Proposals", shortLabel: "P", end: false },
        ]
      : []),
    ...(["tenant_admin", "project_manager", "read_only"].includes(user?.role ?? "")
      ? [
          { to: "/app/projects", label: "Projects", shortLabel: "J", end: false },
        ]
      : []),
    ...(["tenant_admin", "project_manager", "read_only", "sales"].includes(user?.role ?? "")
      ? [
          { to: "/app/inventory", label: "Inventory", shortLabel: "I", end: false },
        ]
      : []),
    ...(["tenant_admin", "design_engineer", "project_manager", "read_only"].includes(user?.role ?? "")
      ? [
          { to: "/app/designs", label: "Design", shortLabel: "D", end: false },
        ]
      : []),
    ...(["tenant_admin", "project_manager", "survey_engineer"].includes(user?.role ?? "")
      ? [
          { to: "/app/surveys", label: "Surveys", shortLabel: "V", end: false },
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
            <Link to="/app" className="text-lg font-bold tracking-tight">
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

          <div className="flex min-w-0 flex-1 items-center justify-end gap-4">
            {searchEnabled && (
              <div className="relative w-full max-w-md">
                <label htmlFor="global-search" className="sr-only">
                  Search Solar360
                </label>
                <input
                  id="global-search"
                  type="search"
                  value={searchQuery}
                  onChange={(event) => {
                    setSearchQuery(event.target.value)
                    setSearchOpen(true)
                  }}
                  onFocus={() => setSearchOpen(true)}
                  onKeyDown={(event) => {
                    if (event.key === "Escape") {
                      setSearchOpen(false)
                    }
                  }}
                  placeholder="Search leads, customers, projects, materials..."
                  className="w-full rounded-md border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-ring"
                  autoComplete="off"
                />

                {searchOpen && searchQuery.trim().length >= 2 && (
                  <div className="absolute left-0 right-0 top-full z-50 mt-2 max-h-96 overflow-y-auto rounded-lg border bg-card p-2 shadow-lg">
                    {searchLoading && (
                      <p className="p-3 text-sm text-muted-foreground">
                        Searching...
                      </p>
                    )}

                    {!searchLoading && searchError && (
                      <p role="alert" className="p-3 text-sm text-destructive">
                        {searchError}
                      </p>
                    )}

                    {!searchLoading && !searchError && searchResults.length === 0 && (
                      <p className="p-3 text-sm text-muted-foreground">
                        No matching records found.
                      </p>
                    )}

                    {!searchLoading && searchResults.map((result) => (
                      <button
                        key={`${result.type}-${result.id}`}
                        type="button"
                        onClick={() => openSearchResult(result)}
                        className="block w-full rounded-md px-3 py-2 text-left hover:bg-accent"
                      >
                        <span className="block text-sm font-medium">
                          {result.title}
                        </span>
                        <span className="mt-1 block text-xs text-muted-foreground">
                          {result.type} · {result.description}
                        </span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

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

