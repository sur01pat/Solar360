import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { MemoryRouter } from "react-router-dom"

import { api } from "@/lib/api"
import CustomerManagementPage from "./CustomerManagementPage"

vi.mock("@/contexts/useAuth", () => ({
  useAuth: () => ({
    user: { id: "user-1", email: "sales@example.com", tenant_id: "tenant-1", role: "sales" },
  }),
}))

vi.mock("@/lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
  },
}))

vi.mock("@/components/shared/SiteMapPicker", () => ({
  SiteMapPicker: () => <div data-testid="site-map-picker">Map picker</div>,
}))

const siteOne = {
  id: "site-1",
  customer_id: "customer-1",
  address: "Green Valley Residency, Bengaluru",
  latitude: 12.9716,
  longitude: 77.5946,
  attributes: {},
  created_at: "2026-12-20T10:00:00Z",
}

const siteTwo = {
  id: "site-2",
  customer_id: "customer-1",
  address: "Whitefield, Bengaluru",
  latitude: 12.9698,
  longitude: 77.75,
  attributes: {},
  created_at: "2026-12-20T11:00:00Z",
}

const customer = {
  id: "customer-1",
  name: "Green Valley Residency",
  email: "customer@example.com",
  phone: "9876543210",
  billing_address: "MG Road, Bengaluru",
  created_at: "2026-12-20T09:00:00Z",
  site_count: 2,
}

describe("CustomerManagementPage", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(api.get).mockImplementation(async (url) => {
      if (url === "/api/v1/customers/") {
        return { data: [customer] } as never
      }
      if (url === "/api/v1/customers/customer-1") {
        return {
          data: { ...customer, sites: [siteOne, siteTwo] },
        } as never
      }
      throw new Error(`Unexpected GET ${url}`)
    })
    vi.mocked(api.post).mockResolvedValue({ data: siteTwo } as never)
  })

  afterEach(() => {
    cleanup()
  })

  it("displays customers and their site counts", async () => {
    render(<MemoryRouter><CustomerManagementPage /></MemoryRouter>)

    expect(
      await screen.findByRole("button", { name: "Green Valley Residency" }),
    ).toBeInTheDocument()
    expect(screen.getByText("customer@example.com")).toBeInTheDocument()
    expect(screen.getByText("9876543210")).toBeInTheDocument()
    expect(screen.getByText("2")).toBeInTheDocument()
  })

  it("opens customer details and displays multiple sites", async () => {
    render(<MemoryRouter><CustomerManagementPage /></MemoryRouter>)

    fireEvent.click(
      await screen.findByRole("button", { name: "Green Valley Residency" }),
    )

    expect(await screen.findByText("MG Road, Bengaluru")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Sites (2)" })).toBeInTheDocument()
    expect(screen.getByText("Green Valley Residency, Bengaluru")).toBeInTheDocument()
    expect(screen.getByText("Whitefield, Bengaluru")).toBeInTheDocument()
  })

  it("shows the Projects tab empty state", async () => {
    render(<MemoryRouter><CustomerManagementPage /></MemoryRouter>)

    fireEvent.click(
      await screen.findByRole("button", { name: "Green Valley Residency" }),
    )

    fireEvent.click(await screen.findByRole("button", { name: "Projects" }))

    expect(
      await screen.findByText("No projects available"),
    ).toBeInTheDocument()
  })

  it("adds another site to an existing customer", async () => {
    render(<MemoryRouter><CustomerManagementPage /></MemoryRouter>)

    fireEvent.click(
      await screen.findByRole("button", { name: "Green Valley Residency" }),
    )

    fireEvent.click(await screen.findByRole("button", { name: "Add Site" }))

    fireEvent.change(screen.getByLabelText("Site address"), {
      target: { value: "Electronic City, Bengaluru" },
    })

    expect(screen.getByTestId("site-map-picker")).toBeInTheDocument()

    fireEvent.click(screen.getByRole("button", { name: "Save Site" }))

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(
        "/api/v1/customers/customer-1/sites",
        {
          address: "Electronic City, Bengaluru",
          latitude: null,
          longitude: null,
        },
      )
    })
  })
})
