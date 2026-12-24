
import { Link } from "react-router-dom"

interface ServerErrorPageProps {
  error?: unknown
}

export function ServerErrorPage({ error }: ServerErrorPageProps) {
  return (
    <main className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <p className="text-sm font-semibold text-muted-foreground">500</p>
      <h1 className="mt-2 text-2xl font-bold">Something went wrong</h1>
      <p className="mt-2 text-sm text-muted-foreground">
        An unexpected error occurred. Please try again.
      </p>

      {import.meta.env.DEV && error instanceof Error && (
        <pre className="mt-4 max-w-full overflow-auto rounded-md bg-muted p-3 text-left text-xs">
          {error.message}
        </pre>
      )}

      <Link
        to="/"
        className="mt-6 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground"
      >
        Return to workspace
      </Link>
    </main>
  )
}
