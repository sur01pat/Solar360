import {
  useMemo,
  useState,
  type ReactNode,
} from "react"

import { TenantContext } from "./tenant-context"
import type { Tenant } from "./tenant-context"

interface TenantProviderProps {
  children: ReactNode
}

export function TenantProvider({ children }: TenantProviderProps) {
  const [tenant, setTenant] = useState<Tenant | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const value = useMemo(
    () => ({
      tenant,
      loading,
      error,
      setTenant,
      setLoading,
      setError,
    }),
    [tenant, loading, error],
  )

  return (
    <TenantContext.Provider value={value}>
      {children}
    </TenantContext.Provider>
  )
}
