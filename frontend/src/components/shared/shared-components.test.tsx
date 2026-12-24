
import { cleanup, fireEvent, render, screen } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"

import { ConfirmDialog } from "./ConfirmDialog"
import { DataTable } from "./DataTable"
import { EmptyState } from "./EmptyState"
import { ErrorBanner } from "./ErrorBanner"
import { OfflineIndicator } from "./OfflineIndicator"
import { PageHeader } from "./PageHeader"
import { PageSkeleton } from "./PageSkeleton"
import { StatusBadge } from "./StatusBadge"

afterEach(() => {
  cleanup()
})

describe("Shared UI components", () => {
  it("renders PageHeader", () => {
    render(
      <PageHeader
        title="Solar360 Dashboard"
        description="Manage solar projects"
      />,
    )

    expect(screen.getByRole("heading", { name: "Solar360 Dashboard" })).toBeInTheDocument()
    expect(screen.getByText("Manage solar projects")).toBeInTheDocument()
  })

  it("renders DataTable with columns and rows", () => {
    render(
      <DataTable
        columns={[
          { key: "name", label: "Project" },
          { key: "status", label: "Status" },
        ]}
        rows={[
          { id: "1", name: "Project Alpha", status: "Active" },
        ]}
        rowKey="id"
      />,
    )

    expect(screen.getByRole("columnheader", { name: "Project" })).toBeInTheDocument()
    expect(screen.getByText("Project Alpha")).toBeInTheDocument()
    expect(screen.getByText("Active")).toBeInTheDocument()
  })

  it("renders StatusBadge", () => {
    render(<StatusBadge status="success" label="Completed" />)

    expect(screen.getByText("Completed")).toBeInTheDocument()
  })

  it("renders EmptyState", () => {
    render(
      <EmptyState
        title="No projects"
        description="Create your first project"
      />,
    )

    expect(screen.getByRole("heading", { name: "No projects" })).toBeInTheDocument()
    expect(screen.getByText("Create your first project")).toBeInTheDocument()
  })

  it("renders and dismisses ErrorBanner", () => {
    const onDismiss = vi.fn()

    render(
      <ErrorBanner
        message="Unable to load projects"
        onDismiss={onDismiss}
      />,
    )

    expect(screen.getByRole("alert")).toBeInTheDocument()

    fireEvent.click(screen.getByRole("button", { name: "Dismiss error" }))

    expect(screen.queryByRole("alert")).not.toBeInTheDocument()
    expect(onDismiss).toHaveBeenCalledOnce()
  })

  it("renders OfflineIndicator when offline", () => {
    const originalOnLine = Object.getOwnPropertyDescriptor(
      navigator,
      "onLine",
    )

    Object.defineProperty(navigator, "onLine", {
      configurable: true,
      value: false,
    })

    render(<OfflineIndicator />)

    expect(screen.getByRole("status")).toHaveTextContent("You are offline")

    if (originalOnLine) {
      Object.defineProperty(navigator, "onLine", originalOnLine)
    } else {
      Reflect.deleteProperty(navigator, "onLine")
    }
  })

  it("renders ConfirmDialog and handles confirmation", () => {
    const onConfirm = vi.fn()
    const onCancel = vi.fn()

    render(
      <ConfirmDialog
        open
        title="Delete project?"
        description="This action cannot be undone."
        confirmLabel="Delete"
        onConfirm={onConfirm}
        onCancel={onCancel}
      />,
    )

    expect(screen.getByRole("alertdialog")).toBeInTheDocument()
    expect(screen.getByText("This action cannot be undone.")).toBeInTheDocument()

    fireEvent.click(screen.getByRole("button", { name: "Delete" }))

    expect(onConfirm).toHaveBeenCalledOnce()
  })

  it("renders PageSkeleton", () => {
    render(<PageSkeleton rows={3} />)

    expect(screen.getByRole("status")).toBeInTheDocument()
    expect(screen.getByText("Loading page content...")).toBeInTheDocument()
  })
})
