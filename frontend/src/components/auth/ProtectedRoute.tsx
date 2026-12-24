import { Navigate, Outlet, useLocation } from "react-router-dom"

import { useAuth } from "@/contexts/useAuth"
import { PageSkeleton } from "@/components/shared/PageSkeleton"
import { EmptyState } from "@/components/shared/EmptyState"

interface ProtectedRouteProps {
  roles?: string[]
}

export function ProtectedRoute({ roles }: ProtectedRouteProps) {
  const { user, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <main className="min-h-screen bg-background p-6">
        <PageSkeleton />
      </main>
    )
  }

  if (!user) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: location }}
      />
    )
  }

  if (roles && !roles.includes(user.role)) {
    return (
      <main className="flex min-h-screen items-center justify-center p-6">
        <div className="w-full max-w-lg">
          <EmptyState
            title="Access denied"
            description="Your account does not have permission to access this page."
          />
        </div>
      </main>
    )
  }

  return <Outlet />
}
