import { render, screen, fireEvent, waitFor, within } from "@testing-library/react"
import { describe, it, expect, vi } from "vitest"
import { MemoryRouter, Route, Routes } from "react-router-dom"

import HomePage from "./HomePage"
import { AuthContext } from "@/contexts/auth-context"

const testUser = {
  id: "user-1",
  db_user_id: "db-user-1",
  email: "admin@example.com",
  tenant_id: "tenant-1",
  role: "tenant_admin",
}

function renderHome(user: typeof testUser | null, loading = false, logout = vi.fn()) {
  return render(
    <AuthContext.Provider
      value={{
        user,
        loading,
        error: null,
        login: vi.fn(),
        logout,
        refreshProfile: vi.fn(),
      }}
    >
      <MemoryRouter initialEntries={["/"]}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/app" element={<div>Workspace page</div>} />
          <Route path="/login" element={<div>Login page</div>} />
          <Route path="/register" element={<div>Registration page</div>} />
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  )
}

describe("HomePage authentication navigation", () => {
  it("shows session-checking state while authentication loads", () => {
    renderHome(null, true)

    expect(within(screen.getByRole("navigation")).getByText("Checking session...")).toBeInTheDocument()
    expect(within(screen.getByRole("navigation")).queryByRole("link", { name: "Sign in" })).not.toBeInTheDocument()
  })

  it("shows sign-in and demo links when signed out", () => {
    renderHome(null)

    expect(within(screen.getByRole("navigation")).getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/login")
    expect(within(screen.getByRole("navigation")).getByRole("link", { name: "Start free demo" })).toHaveAttribute("href", "/register")
  })

  it("shows workspace and sign-out actions when signed in", () => {
    renderHome(testUser)

    expect(within(screen.getByRole("navigation")).getByRole("link", { name: "Open workspace" })).toHaveAttribute("href", "/app")
    expect(screen.getByRole("button", { name: "Sign out" })).toBeInTheDocument()
    expect(screen.queryByRole("link", { name: "Sign in" })).not.toBeInTheDocument()
  })

  it("returns to the public home page even if sign-out rejects", async () => {
    const logout = vi.fn().mockRejectedValue(new Error("Cognito sign-out failed"))
    renderHome(testUser, false, logout)

    fireEvent.click(screen.getByRole("button", { name: "Sign out" }))

    await waitFor(() => expect(logout).toHaveBeenCalledOnce())
    expect(screen.getByRole("heading", { name: /run your entire solar epc business/i })).toBeInTheDocument()
  })
})
