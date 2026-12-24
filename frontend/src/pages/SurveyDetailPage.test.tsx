import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { MemoryRouter, Route, Routes } from "react-router-dom"

import { api } from "@/lib/api"
import { useAuth } from "@/contexts/useAuth"
import SurveyDetailPage from "./SurveyDetailPage"

vi.mock("@/lib/api", () => ({
  api: {
    get: vi.fn(),
    patch: vi.fn(),
    post: vi.fn(),
  },
}))

vi.mock("@/contexts/useAuth", () => ({ useAuth: vi.fn() }))

const survey = {
  id: "survey-1",
  assigned_engineer_id: "engineer-1",
  customer_name: "Green Valley Residency",
  site_address: "Whitefield, Bengaluru",
  status: "Scheduled",
  scheduled_at: "2026-12-23T09:00:00Z",
  roof_type: "Flat",
  usable_area: 1200,
  dimensions: "40 x 30 metres",
  orientation: "South-facing",
  obstructions: "Water tank",
  shading_observations: "Partial morning shade",
  electrical_infrastructure: "Three-phase connection",
  gps_latitude: null,
  gps_longitude: null,
  gps_accuracy_meters: null,
  gps_captured_at: null,
  notes: "Initial site visit",
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/surveys/survey-1"]}>
      <Routes>
        <Route path="/surveys/:surveyId" element={<SurveyDetailPage />} />
      </Routes>
    </MemoryRouter>,
  )
}

describe("SurveyDetailPage", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(useAuth).mockReturnValue({
      user: {
        id: "engineer-1",
        db_user_id: "engineer-1",
        email: "engineer@example.com",
        tenant_id: "tenant-1",
        role: "survey_engineer",
      },
      loading: false,
      error: null,
      login: vi.fn(),
      logout: vi.fn(),
      refreshProfile: vi.fn(),
    })
    vi.mocked(api.get).mockResolvedValue({ data: survey } as never)
    vi.mocked(api.patch).mockResolvedValue({
      data: { ...survey, status: "Draft", roof_type: "Sloped" },
    } as never)
    vi.mocked(api.post).mockResolvedValue({
      data: { ...survey, status: "Submitted" },
    } as never)
  })

  afterEach(() => {
    cleanup()
  })

  it("loads and displays survey details", async () => {
    renderPage()

    expect(
      await screen.findByText("Green Valley Residency — Whitefield, Bengaluru"),
    ).toBeInTheDocument()
    expect(screen.getByDisplayValue("Flat")).toBeInTheDocument()
    expect(screen.getByDisplayValue("40 x 30 metres")).toBeInTheDocument()
    expect(screen.getByText("Capture GPS Location")).toBeInTheDocument()
  })

  it("saves edited survey fields through the API", async () => {
    renderPage()

    const roofType = await screen.findByLabelText("Roof Type")
    fireEvent.change(roofType, { target: { value: "Sloped" } })
    fireEvent.click(screen.getByRole("button", { name: "Save Draft" }))

    await waitFor(() => {
      expect(api.patch).toHaveBeenCalledWith(
        "/api/v1/surveys/survey-1",
        expect.objectContaining({
          roof_type: "Sloped",
          usable_area: "1200",
          gps_latitude: null,
          gps_longitude: null,
        }),
      )
    })
  })

  it("saves the draft and submits it for review", async () => {
    renderPage()

    fireEvent.click(
      await screen.findByRole("button", { name: "Submit for Review" }),
    )

    await waitFor(() => {
      expect(api.patch).toHaveBeenCalledWith(
        "/api/v1/surveys/survey-1",
        expect.any(Object),
      )
      expect(api.post).toHaveBeenCalledWith(
        "/api/v1/surveys/survey-1/submit",
      )
    })
  })

  it("makes survey fields read-only after submission", async () => {
    vi.mocked(api.get).mockResolvedValue({
      data: { ...survey, status: "Submitted" },
    } as never)

    renderPage()

    expect(await screen.findByDisplayValue("Flat")).toBeDisabled()
    expect(
      screen.queryByRole("button", { name: "Save Draft" }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Submit for Review" }),
    ).not.toBeInTheDocument()
  })

  it("uploads a site photo directly to S3 and registers it", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true })
    vi.stubGlobal("fetch", fetchMock)

    vi.mocked(api.post).mockImplementation(async (url) => {
      if (url.endsWith("/photos/upload-url")) {
        return {
          data: {
            upload_url: "https://s3.example.com/upload",
            s3_key: "tenants/test/surveys/survey-1/photo.jpg",
            expires_in: 900,
          },
        } as never
      }
      return { data: { id: "photo-1" } } as never
    })

    renderPage()

    const file = new File(["photo-content"], "roof.jpg", {
      type: "image/jpeg",
    })

    const input = await screen.findByLabelText("Capture or Select Photos")
    fireEvent.change(input, { target: { files: [file] } })

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(
        "/api/v1/surveys/survey-1/photos/upload-url",
        expect.objectContaining({
          file_name: "roof.jpg",
          content_type: "image/jpeg",
          file_size_bytes: file.size,
        }),
      )
      expect(fetchMock).toHaveBeenCalledWith(
        "https://s3.example.com/upload",
        expect.objectContaining({
          method: "PUT",
          headers: { "Content-Type": "image/jpeg" },
          body: file,
        }),
      )
      expect(api.post).toHaveBeenCalledWith(
        "/api/v1/surveys/survey-1/photos",
        expect.objectContaining({
          s3_key: "tenants/test/surveys/survey-1/photo.jpg",
          file_name: "roof.jpg",
          content_type: "image/jpeg",
          file_size_bytes: file.size,
        }),
      )
    })
  })

  it("retrieves and displays a registered site's photo", async () => {
    vi.mocked(api.get).mockImplementation(async (url) => {
      if (url.endsWith("/view-url")) {
        return { data: { view_url: "https://s3.example.com/view-photo" } } as never
      }
      return {
        data: {
          ...survey,
          photos: [{
            id: "photo-1",
            file_name: "roof.jpg",
            content_type: "image/jpeg",
            file_size_bytes: 1024,
          }],
        },
      } as never
    })

    renderPage()

    expect(
      await screen.findByRole("img", { name: "roof.jpg" }),
    ).toHaveAttribute("src", "https://s3.example.com/view-photo")

    expect(api.get).toHaveBeenCalledWith(
      "/api/v1/surveys/survey-1/photos/photo-1/view-url",
    )

    fireEvent.click(screen.getByRole("button", { name: "View roof.jpg" }))
    expect(screen.getByRole("dialog", { name: "Photo: roof.jpg" })).toBeInTheDocument()
    expect(screen.getAllByRole("img", { name: "roof.jpg" })).toHaveLength(2)

    fireEvent.click(screen.getByRole("button", { name: "Close photo" }))
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument()
  })


  it("shows review controls to a Project Manager without engineer editing controls", async () => {
    vi.mocked(useAuth).mockReturnValue({
      user: {
        id: "manager-1",
        db_user_id: "manager-1",
        email: "manager@example.com",
        tenant_id: "tenant-1",
        role: "project_manager",
      },
      loading: false,
      error: null,
      login: vi.fn(),
      logout: vi.fn(),
      refreshProfile: vi.fn(),
    })
    vi.mocked(api.get).mockResolvedValue({
      data: { ...survey, status: "Submitted" },
    } as never)

    renderPage()

    expect(await screen.findByText("Survey Review")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Approve Survey" })).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Return for Clarification" })).toBeDisabled()
    expect(screen.queryByRole("button", { name: "Save Draft" })).not.toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Submit for Review" })).not.toBeInTheDocument()
    expect(screen.getByLabelText("Roof Type")).toBeDisabled()
  })

  it("returns a submitted survey for clarification with required comments", async () => {
    vi.mocked(useAuth).mockReturnValue({
      user: {
        id: "manager-1",
        db_user_id: "manager-1",
        email: "manager@example.com",
        tenant_id: "tenant-1",
        role: "project_manager",
      },
      loading: false,
      error: null,
      login: vi.fn(),
      logout: vi.fn(),
      refreshProfile: vi.fn(),
    })
    vi.mocked(api.get).mockResolvedValue({
      data: { ...survey, status: "Submitted" },
    } as never)
    vi.mocked(api.post).mockResolvedValue({
      data: { ...survey, status: "Returned for Clarification" },
    } as never)

    renderPage()

    const returnButton = await screen.findByRole("button", {
      name: "Return for Clarification",
    })
    expect(returnButton).toBeDisabled()

    fireEvent.change(screen.getByLabelText("Clarification comments"), {
      target: { value: "Please provide roof measurements." },
    })
    fireEvent.click(returnButton)

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(
        "/api/v1/surveys/survey-1/return",
        { comments: "Please provide roof measurements." },
      )
    })
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Survey returned for clarification.",
    )
  })

  it("approves a submitted survey", async () => {
    vi.mocked(useAuth).mockReturnValue({
      user: {
        id: "manager-1",
        db_user_id: "manager-1",
        email: "manager@example.com",
        tenant_id: "tenant-1",
        role: "project_manager",
      },
      loading: false,
      error: null,
      login: vi.fn(),
      logout: vi.fn(),
      refreshProfile: vi.fn(),
    })
    vi.mocked(api.get).mockResolvedValue({
      data: { ...survey, status: "Submitted" },
    } as never)
    vi.mocked(api.post).mockResolvedValue({
      data: { ...survey, status: "Approved" },
    } as never)

    renderPage()

    fireEvent.click(
      await screen.findByRole("button", { name: "Approve Survey" }),
    )

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(
        "/api/v1/surveys/survey-1/approve",
      )
    })
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Survey approved successfully.",
    )
  })


})
