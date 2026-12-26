import { render, screen, fireEvent } from "@testing-library/react"
import { describe, it, expect, vi } from "vitest"
import { MemoryRouter, Route, Routes } from "react-router-dom"

import { AppShell } from "./AppShell"
import { TenantProvider } from "@/contexts/TenantContext"
import { AuthProvider } from "@/contexts/AuthContext"

vi.mock("@/lib/auth/authService", () => ({
  getCurrentSession: vi.fn().mockResolvedValue({ tokens: undefined }),
  signIn: vi.fn(),
  signOut: vi.fn(),
}))

vi.mock("@/lib/api", () => ({
  api: {
    get: vi.fn(),
  },
}))

vi.mock("@/lib/auth/cognito", () => ({
  getIdToken: vi.fn().mockResolvedValue(null),
  cognitoAuth: {},
}))

function renderApp() {
  return render(
    <TenantProvider>
      <AuthProvider>
        <MemoryRouter initialEntries={["/app"]}>
          <Routes>
            <Route path="/" element={<div>Public Home page</div>} />
            <Route path="/app" element={<AppShell />}>
              <Route index element={<div>Workspace content</div>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    </TenantProvider>,
  )
}

describe("AppShell", () => {
  it("shows the loading skeleton while tenant context loads", () => {
    renderApp()
    expect(document.querySelector(".animate-pulse")).toBeTruthy()
  })

  it("renders the application shell after tenant context resolves", async () => {
    renderApp()
    expect(await screen.findByText("Solar360")).toBeInTheDocument()
  })

  it("collapses and expands the sidebar", async () => {
    renderApp()

    const collapseButton = await screen.findByRole("button", {
      name: "Collapse sidebar",
    })

    fireEvent.click(collapseButton)

    expect(
      screen.getByRole("button", { name: "Expand sidebar" }),
    ).toBeInTheDocument()
  })

  it("signs out and redirects to the public home page", async () => {
    renderApp()

    const signOutButton = await screen.findByRole("button", {
      name: "Sign out",
    })

    fireEvent.click(signOutButton)

    expect(await screen.findByText("Public Home page")).toBeInTheDocument()
  })

})

