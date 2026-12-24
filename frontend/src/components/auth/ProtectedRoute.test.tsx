import { render, screen } from "@testing-library/react"
import { describe, it, expect, vi, beforeEach } from "vitest"
import { MemoryRouter, Route, Routes } from "react-router-dom"

import { ProtectedRoute } from "./ProtectedRoute"
import { useAuth } from "@/contexts/useAuth"

vi.mock("@/contexts/useAuth", () => ({
  useAuth: vi.fn(),
}))

const mockUseAuth = vi.mocked(useAuth)

function renderGuard() {
  return render(
    <MemoryRouter initialEntries={["/private"]}>
      <Routes>
        <Route path="/login" element={<div>Login page</div>} />

        <Route element={<ProtectedRoute roles={["platform_admin"]} />}>
          <Route
            path="/private"
            element={<div>Private content</div>}
          />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe("ProtectedRoute", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("redirects logged-out users to login", () => {
    mockUseAuth.mockReturnValue({
      user: null,
      loading: false,
      error: null,
      login: vi.fn(),
      logout: vi.fn(),
      refreshProfile: vi.fn(),
    })

    renderGuard()

    expect(screen.getByText("Login page")).toBeInTheDocument()
  })

  it("denies access when the user has the wrong role", () => {
    mockUseAuth.mockReturnValue({
      user: {
        id: "user-1",
        db_user_id: "user-1",
        email: "test@example.com",
        tenant_id: "tenant-1",
        role: "tenant_admin",
      },
      loading: false,
      error: null,
      login: vi.fn(),
      logout: vi.fn(),
      refreshProfile: vi.fn(),
    })

    renderGuard()

    expect(screen.getByText("Access denied")).toBeInTheDocument()
    expect(screen.queryByText("Private content")).not.toBeInTheDocument()
  })

  it("allows access when the user has the required role", () => {
    mockUseAuth.mockReturnValue({
      user: {
        id: "user-2",
        db_user_id: "user-2",
        email: "admin@example.com",
        tenant_id: "tenant-1",
        role: "platform_admin",
      },
      loading: false,
      error: null,
      login: vi.fn(),
      logout: vi.fn(),
      refreshProfile: vi.fn(),
    })

    renderGuard()

    expect(screen.getByText("Private content")).toBeInTheDocument()
  })
})