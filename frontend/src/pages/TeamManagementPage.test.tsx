import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { api } from "@/lib/api"
import TeamManagementPage from "./TeamManagementPage"

vi.mock("@/lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
  },
}))

const activeUser = {
  id: "user-1",
  email: "sales@example.com",
  role: "sales" as const,
  is_active: true,
}

const inactiveUser = {
  id: "user-2",
  email: "olduser@example.com",
  role: "technician" as const,
  is_active: false,
}

describe("TeamManagementPage", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(api.get).mockResolvedValue({
      data: [activeUser, inactiveUser],
    } as never)
    vi.mocked(api.post).mockResolvedValue({ data: activeUser } as never)
    vi.mocked(api.patch).mockResolvedValue({ data: activeUser } as never)
  })

  afterEach(() => {
    cleanup()
  })

  it("displays active and deactivated users in their respective tabs", async () => {
    render(<TeamManagementPage />)

    expect(await screen.findByText("sales@example.com")).toBeInTheDocument()
    expect(screen.queryByText("olduser@example.com")).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole("button", { name: /Deactivated/ }))

    expect(await screen.findByText("olduser@example.com")).toBeInTheDocument()
    expect(screen.queryByText("sales@example.com")).not.toBeInTheDocument()
  })

  it("invites a user with the selected role", async () => {
    render(<TeamManagementPage />)

    fireEvent.click(
      await screen.findByRole("button", { name: "Invite User" }),
    )

    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "engineer@example.com" },
    })

    fireEvent.change(screen.getByLabelText("Role"), {
      target: { value: "survey_engineer" },
    })

    fireEvent.click(screen.getByRole("button", { name: "Send invitation" }))

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith("/api/v1/users/", {
        email: "engineer@example.com",
        role: "survey_engineer",
      })
    })
  })

  it("updates a user's role", async () => {
    render(<TeamManagementPage />)

    const roleSelect = await screen.findByLabelText(
      "Role for sales@example.com",
    )

    fireEvent.change(roleSelect, {
      target: { value: "project_manager" },
    })

    await waitFor(() => {
      expect(api.patch).toHaveBeenCalledWith(
        "/api/v1/users/user-1/role",
        { role: "project_manager" },
      )
    })
  })


it("deactivates a user after confirmation", async () => {
  render(<TeamManagementPage />)

  const buttons = await screen.findAllByRole("button", {
    name: /^Deactivate$/,
  })

  fireEvent.click(buttons[0])

  expect(screen.getByRole("alertdialog")).toBeInTheDocument()

  const confirmButtons = screen.getAllByRole("button", {
    name: /^Deactivate$/,
  })

  fireEvent.click(confirmButtons[confirmButtons.length - 1])

  await waitFor(() => {
    expect(api.patch).toHaveBeenCalledWith(
      "/api/v1/users/user-1/status",
      undefined,
      { params: { is_active: false } },
    )
  })
})


  it("displays an API error when users cannot be loaded", async () => {
    vi.mocked(api.get).mockRejectedValueOnce(
      new Error("Unable to connect to server"),
    )

    render(<TeamManagementPage />)

    expect(
      await screen.findByRole("alert"),
    ).toHaveTextContent("Unable to connect to server")
  })
})
