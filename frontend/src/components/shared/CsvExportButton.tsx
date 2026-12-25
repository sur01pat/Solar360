import { useState } from "react"
import { api } from "@/lib/api"

export type ExportResource =
  | "leads"
  | "customers"
  | "projects"
  | "materials"
  | "proposals"
  | "surveys"

interface CsvExportButtonProps {
  resource: ExportResource
  params?: Record<string, string | undefined>
}

export function CsvExportButton({
  resource,
  params,
}: CsvExportButtonProps) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")

  async function downloadCsv() {
    setLoading(true)
    setError("")

    try {
      const response = await api.get(
        `/api/v1/exports/${resource}`,
        {
          params,
          responseType: "blob",
        },
      )

      const blob = new Blob([response.data], {
        type: "text/csv;charset=utf-8",
      })

      const objectUrl = URL.createObjectURL(blob)
      const anchor = document.createElement("a")

      anchor.href = objectUrl
      anchor.download = `solar360_${resource}.csv`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(objectUrl)
    } catch {
      setError("CSV download failed. Please try again.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex flex-col items-end gap-1">
      <button
        type="button"
        onClick={() => void downloadCsv()}
        disabled={loading}
        className="rounded-md border px-3 py-2 text-sm font-medium hover:bg-accent disabled:cursor-not-allowed disabled:opacity-50"
      >
        {loading ? "Exporting..." : "Export CSV"}
      </button>
      {error && (
        <span role="alert" className="text-xs text-destructive">
          {error}
        </span>
      )}
    </div>
  )
}
