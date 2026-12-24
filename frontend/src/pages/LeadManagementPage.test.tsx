import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { api } from "@/lib/api"
import LeadManagementPage from "./LeadManagementPage"

vi.mock("@/lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
  },
}))

vi.mock("@/components/shared/SiteMapPicker", () => ({
  SiteMapPicker: () => <div data-testid="site-map-picker">Map picker</div>,
}))

const lead = {
  id: "lead-1",
  reference: "LD-2026-00001",
  customer_name: "Green Valley Residency",
  email: "customer@example.com",
  phone: "9876543210",
  location: "Green Valley, Bengaluru",
  customer_type: "Residential",
  lead_source: "Website",
  requirement_summary: "50 kW rooftop solar installation",
  status: "Qualified" as const,
  owner_user_id: "user-1",
  follow_up_date: null,
  created_at: "2026-12-20T09:00:00Z",
  updated_at: "2026-12-20T09:00:00Z",
  converted_customer_id: null,
}

function mockInitialRequests(
  selectedLead: Omit<typeof lead, "converted_customer_id"> & {
    converted_customer_id: string | null
  } = lead,
) {
  vi.mocked(api.get).mockImplementation(async (url) => {
    if (url === "/api/v1/leads/") {
      return { data: [selectedLead] } as never
    }
    if (url === "/api/v1/leads/owners") {
      return { data: [] } as never
    }
    if (url === `/api/v1/leads/${selectedLead.id}`) {
      return { data: selectedLead } as never
    }
    if (url === `/api/v1/leads/${selectedLead.id}/activities`) {
      return { data: [] } as never
    }
    throw new Error(`Unexpected GET ${url}`)
  })
}

async function openConversionModal() {
  render(<LeadManagementPage />)

  fireEvent.click(
    await screen.findByRole("button", { name: "Green Valley Residency" }),
  )

  fireEvent.click(
    await screen.findByRole("button", { name: "Convert to Customer" }),
  )

  expect(
    await screen.findByRole("heading", { name: "Convert Lead to Customer" }),
  ).toBeInTheDocument()
}

describe("LeadManagementPage conversion", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockInitialRequests()
  })

  afterEach(() => {
    cleanup()
  })

  it("pre-populates customer and site details from the lead", async () => {
    await openConversionModal()

    expect(screen.getByLabelText("Customer name *")).toHaveValue(
      "Green Valley Residency",
    )
    expect(screen.getByLabelText("Email")).toHaveValue("customer@example.com")
    expect(screen.getByLabelText("Phone")).toHaveValue("9876543210")
    expect(screen.getByLabelText("Site address *")).toHaveValue(
      "Green Valley, Bengaluru",
    )
    expect(screen.getByLabelText("Billing address")).toHaveValue("")
    expect(screen.getByTestId("site-map-picker")).toBeInTheDocument()
  })

  it("converts a qualified lead using the entered customer and site details", async () => {
    vi.mocked(api.post).mockResolvedValueOnce({
      data: { customer: { id: "customer-1" } },
    } as never)

    await openConversionModal()

    fireEvent.change(screen.getByLabelText("Billing address"), {
      target: { value: "MG Road, Bengaluru" },
    })

    fireEvent.click(
      screen.getByRole("button", { name: "Confirm Conversion" }),
    )

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(
        "/api/v1/leads/lead-1/convert",
        {
          customer_name: "Green Valley Residency",
          email: "customer@example.com",
          phone: "9876543210",
          billing_address: "MG Road, Bengaluru",
          site_address: "Green Valley, Bengaluru",
          latitude: null,
          longitude: null,
        },
      )
    })

    expect(
      await screen.findByText("Already converted"),
    ).toBeInTheDocument()
  })

  it("displays an API error when conversion fails", async () => {
    vi.mocked(api.post).mockRejectedValueOnce(
      new Error("Conversion failed"),
    )

    await openConversionModal()

    fireEvent.click(
      screen.getByRole("button", { name: "Confirm Conversion" }),
    )

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Conversion failed",
    )
  })

  it("does not offer conversion again for an already converted lead", async () => {
    const convertedLead = {
      ...lead,
      converted_customer_id: "customer-1",
    }
    mockInitialRequests(convertedLead)

    render(<LeadManagementPage />)

    fireEvent.click(
      await screen.findByRole("button", { name: "Green Valley Residency" }),
    )

    expect(await screen.findByText("Already converted")).toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Convert to Customer" }),
    ).not.toBeInTheDocument()
  })
})
