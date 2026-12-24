
import { useState } from "react"

interface ErrorBannerProps {
  message: string
  onDismiss?: () => void
}

export function ErrorBanner({ message, onDismiss }: ErrorBannerProps) {
  const [visible, setVisible] = useState(true)

  if (!visible) return null

  return (
    <div
      role="alert"
      className="flex items-start justify-between gap-4 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800"
    >
      <p>{message}</p>
      <button
        type="button"
        onClick={() => {
          setVisible(false)
          onDismiss?.()
        }}
        className="font-medium hover:underline"
        aria-label="Dismiss error"
      >
        Dismiss
      </button>
    </div>
  )
}
