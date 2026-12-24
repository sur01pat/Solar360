
import { cn } from "@/lib/utils"

type StatusType = "success" | "warning" | "error" | "neutral"

interface StatusBadgeProps {
  status: StatusType
  label: string
}

const statusStyles: Record<StatusType, string> = {
  success: "bg-green-100 text-green-800",
  warning: "bg-amber-100 text-amber-800",
  error: "bg-red-100 text-red-800",
  neutral: "bg-gray-100 text-gray-700",
}

export function StatusBadge({ status, label }: StatusBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium",
        statusStyles[status],
      )}
    >
      {label}
    </span>
  )
}
