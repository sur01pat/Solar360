import axios, { type InternalAxiosRequestConfig } from "axios"
import { getIdToken } from "@/lib/auth/cognito"

type RetryConfig = InternalAxiosRequestConfig & {
  _retry?: boolean
}

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000",
  headers: {
    "Content-Type": "application/json",
  },
})

api.interceptors.request.use(async (config) => {
  const isPublicRegistration =
    config.url?.includes("/api/public/registration") ?? false

  // Public registration and email verification do not require Cognito.
  if (isPublicRegistration) {
    return config
  }

  // Preserve an explicitly supplied token, especially the refreshed token.
  if (!config.headers.Authorization) {
    const token = await getIdToken()

    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
  }

  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error: unknown) => {
    if (!axios.isAxiosError(error) || error.response?.status !== 401) {
      return Promise.reject(error)
    }

    if (error.config?.url?.includes("/api/public/registration")) {
      return Promise.reject(error)
    }

    const originalRequest = error.config as RetryConfig | undefined

    if (!originalRequest || originalRequest._retry) {
      return Promise.reject(error)
    }

    originalRequest._retry = true

    try {
      const refreshedToken = await getIdToken(true)

      if (!refreshedToken) {
        return Promise.reject(error)
      }

      originalRequest.headers.Authorization = `Bearer ${refreshedToken}`

      return api.request(originalRequest)
    } catch {
      return Promise.reject(error)
    }
  },
)