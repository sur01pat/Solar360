import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { MemoryRouter } from "react-router-dom"

import { api } from "@/lib/api"
import SurveyManagementPage from "./SurveyManagementPage"

const mockAuth = vi.hoisted(() => ({
  user: {
    id: "admin-1",
    email: "admin@example.com",
    tenant_id: "tenant-1",
    role: "tenant_admin",
  },
}))

vi.mock("@/contexts/useAuth", () => ({
  useAuth: () => ({ user: mockAuth.user }),
}))

vi.mock("@/lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
  },
}))

const survey = {
  id: "survey-1",
  site_id: "site-1",
  customer_name: "Green Valley Residency",
  site_address: "Whitefield, Bengaluru",
  assigned_engineer_id: "engineer-1",
  scheduled_at: "2026-12-23T09:00:00Z",
  status: "Scheduled",
}

const site = {
  id: "site-1",
  customer_name: "Green Valley Residency",
  address: "Whitefield, Bengaluru",
}

const engineer = {
  id: "engineer-1",
  email: "engineer@example.com",
}

describe("SurveyManagementPage", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockAuth.user = {
      id: "admin-1",
      email: "admin@example.com",
      tenant_id: "tenant-1",
      role: "tenant_admin",
    }

    vi.mocked(api.get).mockImplementation(async (url) => {
      if (url === "/api/v1/surveys/") {
        return { data: [survey] } as never
      }
      if (url === "/api/v1/surveys/lookup/sites") {
        return { data: [site] } as never
      }
      if (url === "/api/v1/surveys/lookup/engineers") {
        return { data: [engineer] } as never
      }
      throw new Error(`Unexpected GET ${url}`)
    })

    vi.mocked(api.post).mockResolvedValue({ data: survey } as never)
  })

  afterEach(() => {
    cleanup()
  })

  it("displays surveys and their statuses", async () => {
    render(
      <MemoryRouter>
        <SurveyManagementPage />
      </MemoryRouter>,
    )

    expect(
      await screen.findByText("Green Valley Residency"),
    ).toBeInTheDocument()
    expect(screen.getByText("Whitefield, Bengaluru")).toBeInTheDocument()
    expect(screen.getByText("engineer@example.com")).toBeInTheDocument()
    expect(screen.getAllByText("Scheduled")).toHaveLength(2)
  })

  it("shows scheduling controls only to authorized roles", async () => {
    mockAuth.user.role = "survey_engineer"

    render(
      <MemoryRouter>
        <SurveyManagementPage />
      </MemoryRouter>,
    )

    expect(await screen.findByText("Green Valley Residency")).toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Schedule Survey" }),
    ).not.toBeInTheDocument()

    expect(api.get).toHaveBeenCalledWith("/api/v1/surveys/")
    expect(api.get).not.toHaveBeenCalledWith(
      "/api/v1/surveys/lookup/sites",
    )
  })

  it("schedules a survey with the selected site and engineer", async () => {
    render(
      <MemoryRouter>
        <SurveyManagementPage />
      </MemoryRouter>,
    )

    fireEvent.click(
      await screen.findByRole("button", { name: "Schedule Survey" }),
    )

    await screen.findByRole("option", {
      name: "Green Valley Residency — Whitefield, Bengaluru",
    })

    fireEvent.change(screen.getByLabelText("Customer Site"), {
      target: { value: "site-1" },
    })
    fireEvent.change(screen.getByLabelText("Survey Engineer"), {
      target: { value: "engineer-1" },
    })

    fireEvent.click(screen.getByRole("button", { name: "Schedule" }))

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(
        "/api/v1/surveys/",
        {
          site_id: "site-1",
          assigned_engineer_id: "engineer-1",
          scheduled_at: null,
        },
      )
    })
  })
})
