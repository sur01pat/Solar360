import { useState } from "react"
import { Link } from "react-router-dom"

export default function RegisterPage() {
  const [message, setMessage] = useState("")

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setMessage(
      "Online registration is not enabled yet. Please check back soon."
    )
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
            Create your demo account
          </h1>
          <p className="mt-2 text-sm text-muted-foreground">
            Explore Solar360 with your own secure workspace and administrator
            access.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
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
          </div>

          <div className="rounded-lg border bg-muted/40 p-3">
            <p className="text-sm font-medium">Your demo workspace</p>
            <p className="mt-1 text-xs leading-5 text-muted-foreground">
              A separate workspace with administrator access will be created
              for each approved registration. Email and mobile verification
              will be required before activation.
            </p>
          </div>

          <button
            type="submit"
            className="w-full rounded-md bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground"
          >
            Request demo access
          </button>
        </form>

        {message && (
          <div role="status" className="mt-4 rounded-md border p-3 text-sm">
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
