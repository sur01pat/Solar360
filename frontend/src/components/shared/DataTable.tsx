
import type { ReactNode } from "react"

interface DataTableColumn {
  key: string
  label: string
}

interface DataTableProps {
  columns: DataTableColumn[]
  rows: Record<string, ReactNode>[]
  rowKey: string
}

export function DataTable({ columns, rows, rowKey }: DataTableProps) {
  return (
    <div className="w-full overflow-x-auto rounded-lg border">
      <table className="w-full text-left text-sm">
        <thead className="bg-muted">
          <tr>
            {columns.map((column) => (
              <th key={column.key} className="px-4 py-3 font-semibold">
                {column.label}
              </th>
            ))}
          </tr>
        </thead>

        <tbody className="divide-y">
          {rows.map((row) => (
            <tr key={String(row[rowKey])} className="hover:bg-muted/50">
              {columns.map((column) => (
                <td key={column.key} className="px-4 py-3">
                  {row[column.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
