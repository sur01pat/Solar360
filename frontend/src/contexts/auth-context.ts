import { createContext } from "react"

export interface AuthUser {
  id: string
  db_user_id: string
  email: string | null
  tenant_id: string
  role: string
}

export interface AuthContextValue {
  user: AuthUser | null
  loading: boolean
  error: string | null
  login: (email: string, password: string) => Promise<unknown>
  logout: () => Promise<void>
  refreshProfile: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | undefined>(
  undefined,
)