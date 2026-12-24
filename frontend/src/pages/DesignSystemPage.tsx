
import { useState } from "react"
import { PageHeader } from "@/components/shared/PageHeader"
import { DataTable } from "@/components/shared/DataTable"
import { StatusBadge } from "@/components/shared/StatusBadge"
import { EmptyState } from "@/components/shared/EmptyState"
import { ErrorBanner } from "@/components/shared/ErrorBanner"
import { OfflineIndicator } from "@/components/shared/OfflineIndicator"
import { ConfirmDialog } from "@/components/shared/ConfirmDialog"
import { PageSkeleton } from "@/components/shared/PageSkeleton"

function DesignSystemPage() {
  const [showError, setShowError] = useState(true)
  const [showDialog, setShowDialog] = useState(false)
  const [message, setMessage] = useState("")

  const columns = [
    { key: "name", label: "Component" },
    { key: "status", label: "Status" },
    { key: "description", label: "Description" },
  ]

  const rows = [
    { name: "PageHeader", status: <StatusBadge status="success" label="Ready" />, description: "Page title and actions" },
    { name: "DataTable", status: <StatusBadge status="success" label="Ready" />, description: "Structured data display" },
    { name: "StatusBadge", status: <StatusBadge status="success" label="Ready" />, description: "Status indicators" },
    { name: "EmptyState", status: <StatusBadge status="success" label="Ready" />, description: "Empty data presentation" },
    { name: "ErrorBanner", status: <StatusBadge status="success" label="Ready" />, description: "Application error feedback" },
    { name: "OfflineIndicator", status: <StatusBadge status="success" label="Ready" />, description: "Network connectivity" },
    { name: "ConfirmDialog", status: <StatusBadge status="success" label="Ready" />, description: "Action confirmation" },
    { name: "PageSkeleton", status: <StatusBadge status="success" label="Ready" />, description: "Loading placeholder" },
  ]

  return (
    <div className="min-h-screen bg-background text-foreground">
      <OfflineIndicator />

      <main className="mx-auto max-w-6xl space-y-10 p-6 md:p-10">
        <PageHeader
          title="Solar360 Design System"
          description="Shared components and application design standards."
        />

        <section className="space-y-4">
          <h2 className="text-lg font-semibold">Status Badges</h2>
          <div className="flex flex-wrap gap-3">
            <StatusBadge status="success" label="Success" />
            <StatusBadge status="warning" label="Warning" />
            <StatusBadge status="error" label="Error" />
            <StatusBadge status="neutral" label="Neutral" />
          </div>
        </section>

        <section className="space-y-4">
          <h2 className="text-lg font-semibold">Data Table</h2>
          <DataTable columns={columns} rows={rows} rowKey="name" />
        </section>

        <section className="space-y-4">
          <h2 className="text-lg font-semibold">Empty State</h2>
          <EmptyState
            title="No records found"
            description="There are currently no records to display."
            action={
              <button className="rounded-md bg-blue-800 px-4 py-2 text-sm text-white">
                Add Record
              </button>
            }
          />
        </section>

        <section className="space-y-4">
          <h2 className="text-lg font-semibold">Error Banner</h2>
          {showError ? (
            <ErrorBanner
              message="Unable to load records. Please try again."
              onDismiss={() => setShowError(false)}
            />
          ) : (
            <button
              className="rounded-md border px-4 py-2 text-sm"
              onClick={() => setShowError(true)}
            >
              Show Error Banner
            </button>
          )}
        </section>

        <section className="space-y-4">
          <h2 className="text-lg font-semibold">Confirmation Dialog</h2>
          <button
            className="rounded-md bg-red-600 px-4 py-2 text-sm text-white"
            onClick={() => setShowDialog(true)}
          >
            Test Confirmation
          </button>
          {message && <p className="text-sm text-muted-foreground">{message}</p>}
          <ConfirmDialog
            open={showDialog}
            title="Confirm action"
            description="Are you sure you want to proceed?"
            confirmLabel="Proceed"
            onConfirm={() => {
              setShowDialog(false)
              setMessage("Confirmation successful.")
            }}
            onCancel={() => setShowDialog(false)}
          />
        </section>

        <section className="space-y-4">
          <h2 className="text-lg font-semibold">Page Skeleton</h2>
          <PageSkeleton rows={3} />
        </section>

        <section className="space-y-4">
          <h2 className="text-lg font-semibold">Page Header</h2>
          <PageHeader
            title="Lead Management"
            description="Manage and track solar project leads."
            actions={
              <button className="rounded-md bg-blue-800 px-4 py-2 text-sm text-white">
                Add Lead
              </button>
            }
          />
        </section>
      </main>
    </div>
  )
}

export default DesignSystemPage


