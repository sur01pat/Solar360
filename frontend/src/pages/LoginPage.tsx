import { useState } from "react"
import { Navigate, useNavigate } from "react-router-dom"

import { useAuth } from "@/contexts/useAuth"
import {
  requestPasswordReset,
  confirmPasswordReset,
} from "@/lib/auth/authService"

export default function LoginPage() {
  const navigate = useNavigate()
  const { login, user, loading: authLoading } = useAuth()

  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [code, setCode] = useState("")
  const [newPassword, setNewPassword] = useState("")
  const [mode, setMode] = useState<"login" | "request-reset" | "confirm-reset">("login")
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const [message, setMessage] = useState("")

  async function handleLogin(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError("")
    setMessage("")
    setLoading(true)

    try {
      const result = await login(email, password) as {
        isSignedIn: boolean
        nextStep?: { signInStep?: string }
      }

      if (result.isSignedIn) {
        navigate("/app", { replace: true })
      } else {
        setMessage(
          `Additional sign-in step required: ${result.nextStep?.signInStep ?? "Please contact your administrator."}`,
        )
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to sign in.")
    } finally {
      setLoading(false)
    }
  }

  async function handleRequestReset(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError("")
    setMessage("")
    setLoading(true)

    try {
      const result = await requestPasswordReset(email)

      if (result.nextStep.resetPasswordStep === "DONE") {
        setMessage("Password reset is already complete. Return to login.")
        setMode("login")
      } else {
        setMessage("A password reset code has been sent to your registered contact.")
        setMode("confirm-reset")
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to request password reset.")
    } finally {
      setLoading(false)
    }
  }

  async function handleConfirmReset(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError("")
    setMessage("")
    setLoading(true)

    try {
      await confirmPasswordReset(email, code, newPassword)
      setMessage("Password reset successfully. You can now sign in.")
      setMode("login")
      setPassword("")
      setCode("")
      setNewPassword("")
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to reset password.")
    } finally {
      setLoading(false)
    }
  }

  if (authLoading) {
    return (
      <main className="flex min-h-screen items-center justify-center">
        <p>Checking your session...</p>
      </main>
    )
  }

  if (user) {
    return <Navigate to="/app" replace />
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-4 py-12">
      <section className="w-full max-w-md rounded-xl border bg-card p-8 shadow-sm">
        <div className="mb-8 text-center">
          <div className="text-3xl font-bold tracking-tight">Solar360</div>
          <p className="mt-2 text-sm text-muted-foreground">
            Solar EPC Management Platform
          </p>
        </div>

        {mode === "login" && (
          <>
            <h1 className="text-xl font-semibold">Sign in</h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Enter your account credentials to continue.
            </p>

            <form onSubmit={handleLogin} className="mt-6 space-y-4">
              <div>
                <label htmlFor="email" className="mb-1 block text-sm font-medium">
                  Email
                </label>
                <input
                  id="email"
                  type="email"
                  autoComplete="username"
                  required
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label htmlFor="password" className="mb-1 block text-sm font-medium">
                  Password
                </label>
                <input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
              >
                {loading ? "Signing in..." : "Sign in"}
              </button>
            </form>

            <button
              type="button"
              onClick={() => {
                setError("")
                setMessage("")
                setMode("request-reset")
              }}
              className="mt-4 text-sm text-primary hover:underline"
            >
              Forgot password?
            </button>
          </>
        )}

        {mode === "request-reset" && (
          <>
            <h1 className="text-xl font-semibold">Reset password</h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Enter your registered email to receive a reset code.
            </p>

            <form onSubmit={handleRequestReset} className="mt-6 space-y-4">
              <input
                type="email"
                required
                aria-label="Registered email"
                placeholder="Email address"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className="w-full rounded-md border bg-background px-3 py-2 text-sm"
              />
              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
              >
                {loading ? "Sending code..." : "Send reset code"}
              </button>
            </form>
          </>
        )}

        {mode === "confirm-reset" && (
          <>
            <h1 className="text-xl font-semibold">Choose a new password</h1>
            <form onSubmit={handleConfirmReset} className="mt-6 space-y-4">
              <input
                required
                aria-label="Verification code"
                placeholder="Verification code"
                value={code}
                onChange={(event) => setCode(event.target.value)}
                className="w-full rounded-md border bg-background px-3 py-2 text-sm"
              />
              <input
                type="password"
                required
                minLength={8}
                autoComplete="new-password"
                aria-label="New password"
                placeholder="New password"
                value={newPassword}
                onChange={(event) => setNewPassword(event.target.value)}
                className="w-full rounded-md border bg-background px-3 py-2 text-sm"
              />
              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-50"
              >
                {loading ? "Updating..." : "Update password"}
              </button>
            </form>
          </>
        )}

        {error && (
          <div role="alert" className="mt-4 rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">
            {error}
          </div>
        )}

        {message && (
          <div role="status" className="mt-4 rounded-md border p-3 text-sm">
            {message}
          </div>
        )}

        {mode !== "login" && (
          <button
            type="button"
            onClick={() => {
              setMode("login")
              setError("")
              setMessage("")
            }}
            className="mt-4 text-sm text-primary hover:underline"
          >
            Back to sign in
          </button>
        )}
      </section>
    </main>
  )
}
