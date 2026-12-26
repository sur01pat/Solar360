import { useState, type FormEvent } from "react"
import { Link } from "react-router-dom"
import axios from "axios"
import { api } from "@/lib/api"

type RegistrationStage = "details" | "verification" | "complete"

function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === "string") return detail
    if (error.response?.status === 429) {
      return "Too many requests. Please wait before trying again."
    }
  }

  return "Something went wrong. Please try again."
}

export default function RegisterPage() {
  const [stage, setStage] = useState<RegistrationStage>("details")
  const [registrationId, setRegistrationId] = useState("")
  const [email, setEmail] = useState("")
  const [code, setCode] = useState("")
  const [message, setMessage] = useState("")
  const [busy, setBusy] = useState(false)
  const [tenantId, setTenantId] = useState("")

  async function handleRegistration(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMessage("")
    setBusy(true)

    const form = new FormData(event.currentTarget)

    try {
      const response = await api.post("/api/public/registration", {
        full_name: String(form.get("fullName") ?? "").trim(),
        company_name: String(form.get("company") ?? "").trim(),
        email: String(form.get("email") ?? "").trim().toLowerCase(),
        mobile: String(form.get("mobile") ?? "").trim(),
      })

      setRegistrationId(response.data.registration_id)
      setEmail(String(form.get("email") ?? "").trim())
      setStage("verification")
      setMessage(
        "If this address can receive verification email, a six-digit code has been sent."
      )
    } catch (error) {
      setMessage(getErrorMessage(error))
    } finally {
      setBusy(false)
    }
  }

  async function handleVerification(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMessage("")
    setBusy(true)

    try {
      const response = await api.post(
        "/api/public/registration/verify-email",
        {
          registration_id: registrationId,
          code,
        }
      )

      setTenantId(response.data.tenant_id)
      setStage("complete")
      setMessage(response.data.message)
    } catch (error) {
      setMessage(getErrorMessage(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-4 py-12">
      <section className="w-full max-w-lg rounded-xl border bg-card p-8 shadow-sm">
        <div className="mb-8 text-center">
          <div className="text-3xl font-bold tracking-tight">Solar360</div>
          <p className="mt-2 text-sm text-muted-foreground">
            Solar EPC Management Platform
          </p>
        </div>

        <div className="mb-6">
          <div className="mb-3 inline-flex rounded-full bg-secondary px-3 py-1 text-xs font-medium text-secondary-foreground">
            14-day free demo
          </div>

          <h1 className="text-2xl font-semibold tracking-tight">
            {stage === "details" && "Create your demo account"}
            {stage === "verification" && "Verify your email"}
            {stage === "complete" && "Your workspace is ready"}
          </h1>

          <p className="mt-2 text-sm text-muted-foreground">
            {stage === "details" &&
              "Get your own secure Solar360 workspace with administrator access."}
            {stage === "verification" &&
              `Enter the six-digit verification code sent to ${email}.`}
            {stage === "complete" &&
              "Your Solar360 demo workspace and administrator account have been created."}
          </p>
        </div>

        {stage === "details" && (
          <form onSubmit={handleRegistration} className="space-y-4">
            <div>
              <label htmlFor="fullName" className="mb-1 block text-sm font-medium">
                Full name
              </label>
              <input
                id="fullName"
                name="fullName"
                type="text"
                autoComplete="name"
                required
                minLength={2}
                maxLength={255}
                placeholder="Your full name"
                className="w-full rounded-md border bg-background px-3 py-2.5 text-sm"
              />
            </div>

            <div>
              <label htmlFor="company" className="mb-1 block text-sm font-medium">
                Company name
              </label>
              <input
                id="company"
                name="company"
                type="text"
                autoComplete="organization"
                required
                minLength={2}
                maxLength={255}
                placeholder="Your company"
                className="w-full rounded-md border bg-background px-3 py-2.5 text-sm"
              />
            </div>

            <div>
              <label htmlFor="email" className="mb-1 block text-sm font-medium">
                Work email
              </label>
              <input
                id="email"
                name="email"
                type="email"
                autoComplete="email"
                required
                maxLength={320}
                placeholder="you@company.com"
                className="w-full rounded-md border bg-background px-3 py-2.5 text-sm"
              />
            </div>

            <div>
              <label htmlFor="mobile" className="mb-1 block text-sm font-medium">
                Mobile number
              </label>
              <input
                id="mobile"
                name="mobile"
                type="tel"
                autoComplete="tel"
                required
                placeholder="+91 98765 43210"
                className="w-full rounded-md border bg-background px-3 py-2.5 text-sm"
              />
              <p className="mt-1 text-xs text-muted-foreground">
                Collected for contact purposes. Mobile OTP verification is not
                required.
              </p>
            </div>

            <div className="rounded-lg border bg-muted/40 p-3">
              <p className="text-sm font-medium">Your demo workspace</p>
              <p className="mt-1 text-xs leading-5 text-muted-foreground">
                A separate workspace with administrator access and a 14-day
                demo period will be created after email verification.
              </p>
            </div>

            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-md bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground disabled:opacity-50"
            >
              {busy ? "Submitting..." : "Request demo access"}
            </button>
          </form>
        )}

        {stage === "verification" && (
          <form onSubmit={handleVerification} className="space-y-4">
            <div>
              <label htmlFor="code" className="mb-1 block text-sm font-medium">
                Email verification code
              </label>
              <input
                id="code"
                name="code"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="[0-9]{6}"
                minLength={6}
                maxLength={6}
                required
                value={code}
                onChange={(event) =>
                  setCode(event.target.value.replace(/\D/g, "").slice(0, 6))
                }
                placeholder="Enter 6-digit code"
                className="w-full rounded-md border bg-background px-3 py-2.5 text-center text-lg tracking-[0.4em]"
              />
              <p className="mt-2 text-xs text-muted-foreground">
                Check your inbox and spam folder. The code expires after 10
                minutes.
              </p>
            </div>

            <button
              type="submit"
              disabled={busy || code.length !== 6}
              className="w-full rounded-md bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground disabled:opacity-50"
            >
              {busy ? "Verifying and creating workspace..." : "Verify email"}
            </button>
          </form>
        )}

        {stage === "complete" && (
          <div className="space-y-4">
            <div className="rounded-lg border bg-muted/40 p-4">
              <p className="text-sm font-medium">Workspace created</p>
              <p className="mt-1 text-xs text-muted-foreground">
                Your administrator account is ready. Follow the activation
                instructions sent to your email to set your password.
              </p>
              {tenantId && (
                <p className="mt-3 break-all text-xs text-muted-foreground">
                  Workspace reference: {tenantId}
                </p>
              )}
            </div>

            <Link
              to="/login"
              className="block w-full rounded-md bg-primary px-4 py-2.5 text-center text-sm font-medium text-primary-foreground"
            >
              Continue to sign in
            </Link>
          </div>
        )}

        {message && (
          <div role="status" aria-live="polite" className="mt-4 rounded-md border p-3 text-sm">
            {message}
          </div>
        )}

        <p className="mt-6 text-center text-sm text-muted-foreground">
          Already have an account?{" "}
          <Link to="/login" className="font-medium text-primary hover:underline">
            Sign in
          </Link>
        </p>
      </section>
    </main>
  )
}
