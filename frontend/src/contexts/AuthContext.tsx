import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react"

import { AuthContext, type AuthUser } from "./auth-context"
import type { Tenant } from "@/contexts/tenant-context"
import { useTenant } from "@/contexts/useTenant"
import { api } from "@/lib/api"
import {
  getCurrentSession,
  signIn as cognitoSignIn,
  signOut as cognitoSignOut,
} from "@/lib/auth/authService"

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const {
    setTenant,
    setLoading: setTenantLoading,
    setError: setTenantError,
  } = useTenant()

  const refreshProfile = useCallback(async () => {
    const session = await getCurrentSession()

    if (!session.tokens?.idToken) {
      setUser(null)
      setTenant(null)
      return
    }

    const response = await api.get<{
      user: AuthUser
      tenant: Tenant
    }>("/api/auth/me")

    setUser(response.data.user)
    setTenant(response.data.tenant)
    setError(null)
    setTenantError(null)
  }, [setTenant, setTenantError])

  const login = useCallback(async (email: string, password: string) => {
    setError(null)

    try {
      const result = await cognitoSignIn(email, password)

      if (result.isSignedIn) {
        await refreshProfile()
      }

      return result
    } catch (cause) {
      const message =
        cause instanceof Error ? cause.message : "Unable to sign in."

      setError(message)
      throw cause
    }
  }, [refreshProfile])

  const logout = useCallback(async () => {
    await cognitoSignOut()
    setUser(null)
    setTenant(null)
    setError(null)
  }, [setTenant])

  useEffect(() => {
    let active = true

    async function initialize() {
      try {
        await refreshProfile()
      } catch {
        if (active) {
          setUser(null)
          setTenant(null)
          setError(null)
        }
      } finally {
        if (active) {
          setLoading(false)
          setTenantLoading(false)
        }
      }
    }

    void initialize()

    return () => {
      active = false
    }
  }, [refreshProfile, setTenant, setTenantLoading])

  const value = useMemo(
    () => ({
      user,
      loading,
      error,
      login,
      logout,
      refreshProfile,
    }),
    [user, loading, error, login, logout, refreshProfile],
  )

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}