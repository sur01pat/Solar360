import { act, render, screen, waitFor } from "@testing-library/react"
import { describe, it, expect, vi, beforeEach } from "vitest"

import { TenantProvider } from "./TenantContext"
import { AuthProvider } from "./AuthContext"
import { useAuth } from "./useAuth"
import { useTenant } from "./useTenant"

import {
  getCurrentSession,
  signIn,
  signOut,
} from "@/lib/auth/authService"
import { api } from "@/lib/api"

vi.mock("@/lib/auth/authService", () => ({
  getCurrentSession: vi.fn(),
  signIn: vi.fn(),
  signOut: vi.fn(),
}))

vi.mock("@/lib/api", () => ({
  api: {
    get: vi.fn(),
  },
}))

function AuthProbe() {
  const auth = useAuth()
  const tenantContext = useTenant()

  return (
    <div>
      <span data-testid="loading">{String(auth.loading)}</span>
      <span data-testid="user">{auth.user?.email ?? "no-user"}</span>
      <span data-testid="tenant">{tenantContext.tenant?.name ?? "no-tenant"}</span>
      <span data-testid="error">{auth.error ?? "no-error"}</span>

      <button onClick={async () => { try { await auth.login("user@example.com", "Password123!") } catch { /* expected in failure test */ } }}>
        Login
      </button>
      <button onClick={async () => { try { await auth.logout() } catch { /* expected in failure test */ } }}>
        Logout
      </button>
    </div>
  )
}

function renderAuth() {
  return render(
    <TenantProvider>
      <AuthProvider>
        <AuthProbe />
      </AuthProvider>
    </TenantProvider>,
  )
}

const mockUser = {
  id: "cognito-user-1",
  db_user_id: "db-user-1",
  email: "user@example.com",
  tenant_id: "tenant-1",
  role: "tenant_admin",
}

const mockTenant = {
  id: "tenant-1",
  name: "Solar360 Test Tenant",
}

const mockSession = {
  tokens: {
    idToken: {
      toString: () => "test-id-token",
    },
  },
}

describe("AuthContext", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(getCurrentSession).mockResolvedValue({
      tokens: undefined,
    } as never)
  })

  it("restores an existing session and loads user and tenant", async () => {
    vi.mocked(getCurrentSession).mockResolvedValue(mockSession as never)
    vi.mocked(api.get).mockResolvedValue({
      data: { user: mockUser, tenant: mockTenant },
    } as never)

    renderAuth()

    expect(await screen.findByText("user@example.com")).toBeInTheDocument()
    expect(screen.getByTestId("tenant")).toHaveTextContent("Solar360 Test Tenant")
    expect(screen.getByTestId("loading")).toHaveTextContent("false")

    expect(api.get).toHaveBeenCalledWith(
      "/api/auth/me",
      expect.objectContaining({
        headers: { Authorization: "Bearer test-id-token" },
      }),
    )
  })

  it("remains unauthenticated when no Cognito session exists", async () => {
    renderAuth()

    await waitFor(() => {
      expect(screen.getByTestId("loading")).toHaveTextContent("false")
    })

    expect(screen.getByTestId("user")).toHaveTextContent("no-user")
    expect(screen.getByTestId("tenant")).toHaveTextContent("no-tenant")
    expect(api.get).not.toHaveBeenCalled()
  })

  it("loads the profile after successful login", async () => {
    vi.mocked(signIn).mockResolvedValue({ isSignedIn: true } as never)
    vi.mocked(getCurrentSession)
      .mockResolvedValueOnce({ tokens: undefined } as never)
      .mockResolvedValueOnce(mockSession as never)
    vi.mocked(api.get).mockResolvedValue({
      data: { user: mockUser, tenant: mockTenant },
    } as never)

    renderAuth()

    await waitFor(() => {
      expect(screen.getByTestId("loading")).toHaveTextContent("false")
    })

    await act(async () => {
      screen.getByRole("button", { name: "Login" }).click()
    })

    expect(signIn).toHaveBeenCalledWith("user@example.com", "Password123!")
    expect(await screen.findByText("user@example.com")).toBeInTheDocument()
    expect(screen.getByTestId("tenant")).toHaveTextContent("Solar360 Test Tenant")
  })

  it("reports failed login without authenticating the user", async () => {
    vi.mocked(signIn).mockRejectedValue(new Error("Incorrect username or password"))

    renderAuth()

    await waitFor(() => {
      expect(screen.getByTestId("loading")).toHaveTextContent("false")
    })

    await act(async () => {
      screen.getByRole("button", { name: "Login" }).click()
    })

    expect(screen.getByTestId("user")).toHaveTextContent("no-user")
    expect(screen.getByTestId("error")).toHaveTextContent(
      "Incorrect username or password",
    )
  })

  it("calls Cognito sign-out and clears user and tenant state", async () => {
    vi.mocked(getCurrentSession).mockResolvedValue(mockSession as never)
    vi.mocked(api.get).mockResolvedValue({
      data: { user: mockUser, tenant: mockTenant },
    } as never)

    renderAuth()

    expect(await screen.findByText("user@example.com")).toBeInTheDocument()

    await act(async () => {
      screen.getByRole("button", { name: "Logout" }).click()
    })

    expect(signOut).toHaveBeenCalledOnce()
    expect(screen.getByTestId("user")).toHaveTextContent("no-user")
    expect(screen.getByTestId("tenant")).toHaveTextContent("no-tenant")
  })

  it("clears local state even when Cognito sign-out fails", async () => {
    vi.mocked(getCurrentSession).mockResolvedValue(mockSession as never)
    vi.mocked(api.get).mockResolvedValue({
      data: { user: mockUser, tenant: mockTenant },
    } as never)
    vi.mocked(signOut).mockRejectedValue(new Error("Cognito sign-out failed"))

    renderAuth()

    expect(await screen.findByText("user@example.com")).toBeInTheDocument()

    await act(async () => {
      screen.getByRole("button", { name: "Logout" }).click()
    })

    expect(signOut).toHaveBeenCalledOnce()
    expect(screen.getByTestId("user")).toHaveTextContent("no-user")
    expect(screen.getByTestId("tenant")).toHaveTextContent("no-tenant")
  })
})
