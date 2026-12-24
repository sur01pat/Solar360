
interface PageSkeletonProps {
  rows?: number
}

export function PageSkeleton({ rows = 5 }: PageSkeletonProps) {
  return (
    <div
      className="space-y-6"
      aria-label="Loading"
      role="status"
    >
      <div className="animate-pulse space-y-2">
        <div className="h-7 w-48 rounded bg-gray-200" />
        <div className="h-4 w-72 max-w-full rounded bg-gray-200" />
      </div>

      <div className="space-y-3 rounded-lg border border-gray-200 p-4">
        {Array.from({ length: rows }, (_, index) => (
          <div
            key={index}
            className="h-12 w-full animate-pulse rounded bg-gray-200"
          />
        ))}
      </div>

      <span className="sr-only">Loading page content...</span>
    </div>
  )
}

