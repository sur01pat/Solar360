import { createContext } from "react"

export interface Tenant {
  id: string
  name: string
  slug: string
  status: string
  plan: string
  logo_s3_key?: string | null
  settings: Record<string, unknown>
}

export interface TenantContextValue {
  tenant: Tenant | null
  loading: boolean
  error: string | null
  setTenant: (tenant: Tenant | null) => void
  setLoading: (loading: boolean) => void
  setError: (error: string | null) => void
}

export const TenantContext = createContext<TenantContextValue | undefined>(
  undefined,
)