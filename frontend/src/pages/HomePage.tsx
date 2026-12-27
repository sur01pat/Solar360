import { Link, useNavigate } from "react-router-dom"
import { useAuth } from "@/contexts/useAuth"

const capabilities = [
  ["01", "Lead management", "Capture and manage enquiries through your sales pipeline."],
  ["02", "Proposals", "Prepare professional solar proposals and pricing."],
  ["03", "Site surveys", "Record site details and survey information."],
  ["04", "Solar design", "Manage system designs, components and bills of materials."],
  ["05", "Material management", "Track inventory, serial numbers and warranties."],
  ["06", "Project execution", "Manage installation and commissioning activities."],
  ["07", "AMC & maintenance", "Manage service schedules and ongoing maintenance."],
  ["08", "Business visibility", "See operational progress across your EPC business."],
]

export default function HomePage() {
  const { user, loading, logout } = useAuth()
  const navigate = useNavigate()

  async function handleLogout() {
    try {
      await logout()
    } catch {
      // Application state is cleared by AuthContext even on an error.
    } finally {
      navigate("/", { replace: true })
    }
  }

  return (
    <main className="min-h-screen bg-white text-black">
      <header className="border-b border-neutral-200">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
          <Link to="/" className="text-2xl font-bold tracking-tight">
            Solar360
          </Link>

          <nav className="flex items-center gap-6 text-sm">
            <a href="#capabilities" className="hidden text-neutral-600 hover:text-black sm:inline">
              Capabilities
            </a>
            <a href="#how-it-works" className="hidden text-neutral-600 hover:text-black sm:inline">
              How it works
            </a>
            {loading ? (
              <span className="text-neutral-500">Checking session...</span>
            ) : user ? (
              <>
                <Link to="/app" className="text-neutral-700 hover:text-black">
                  Open workspace
                </Link>
                <button
                  type="button"
                  onClick={() => void handleLogout()}
                  className="border border-black px-4 py-2 font-medium hover:bg-black hover:text-white"
                >
                  Sign out
                </button>
              </>
            ) : (
              <>
                <Link to="/login" className="text-neutral-700 hover:text-black">
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="border border-black px-4 py-2 font-medium hover:bg-black hover:text-white"
                >
                  Start free demo
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>

      <section className="mx-auto max-w-6xl px-6 pb-20 pt-24 sm:pb-28 sm:pt-32">
        <div className="max-w-4xl">
          <p className="mb-6 text-sm font-semibold uppercase tracking-[0.18em] text-neutral-500">
            Solar EPC Management Platform
          </p>

          <h1 className="text-4xl font-semibold leading-tight tracking-tight sm:text-6xl">
            Run your entire solar EPC business in one place.
          </h1>

          <p className="mt-7 max-w-2xl text-lg leading-8 text-neutral-600">
            From the first customer enquiry to proposals, site surveys,
            solar design, materials, project execution and maintenance.
            Manage your complete solar business with Solar360.
          </p>

          <div className="mt-9 flex flex-wrap items-center gap-4">
            {user ? (
              <Link
                to="/app"
                className="border border-black bg-black px-6 py-3 text-sm font-medium text-white hover:bg-neutral-800"
              >
                Open workspace
              </Link>
            ) : loading ? (
              <span className="text-sm text-neutral-500">Checking session...</span>
            ) : (
              <Link
                to="/register"
                className="border border-black bg-black px-6 py-3 text-sm font-medium text-white hover:bg-neutral-800"
              >
                Start your 14-day free demo
              </Link>
            )}
            <a
              href="#capabilities"
              className="border border-neutral-300 px-6 py-3 text-sm font-medium hover:border-black"
            >
              Explore capabilities
            </a>
          </div>

          <p className="mt-5 text-sm text-neutral-500">
            Your own secure demo workspace. No payment required to get started.
          </p>
        </div>
      </section>

      <section id="capabilities" className="border-y border-neutral-200 bg-neutral-50">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <div className="max-w-2xl">
            <p className="text-sm font-semibold uppercase tracking-[0.16em] text-neutral-500">
              One connected platform
            </p>
            <h2 className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl">
              Everything your solar EPC business needs.
            </h2>
            <p className="mt-4 leading-7 text-neutral-600">
              Bring your sales, operations and service activities together
              instead of managing them across disconnected tools.
            </p>
          </div>

          <div className="mt-12 grid gap-x-12 sm:grid-cols-2">
            {capabilities.map(([number, title, description]) => (
              <div key={number} className="border-t border-neutral-300 py-6">
                <div className="flex gap-5">
                  <span className="pt-1 text-sm text-neutral-400">{number}</span>
                  <div>
                    <h3 className="text-lg font-semibold">{title}</h3>
                    <p className="mt-2 text-sm leading-6 text-neutral-600">
                      {description}
                    </p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="how-it-works" className="mx-auto max-w-6xl px-6 py-20">
        <p className="text-sm font-semibold uppercase tracking-[0.16em] text-neutral-500">
          How it works
        </p>
        <h2 className="mt-4 max-w-2xl text-3xl font-semibold tracking-tight sm:text-4xl">
          One workflow. From enquiry to ongoing service.
        </h2>

        <div className="mt-10 grid gap-8 sm:grid-cols-3">
          <div>
            <p className="text-sm text-neutral-400">01</p>
            <h3 className="mt-3 font-semibold">Win the customer</h3>
            <p className="mt-2 text-sm leading-6 text-neutral-600">
              Manage leads, conduct surveys and prepare proposals.
            </p>
          </div>
          <div>
            <p className="text-sm text-neutral-400">02</p>
            <h3 className="mt-3 font-semibold">Deliver the project</h3>
            <p className="mt-2 text-sm leading-6 text-neutral-600">
              Manage designs, materials, installation and commissioning.
            </p>
          </div>
          <div>
            <p className="text-sm text-neutral-400">03</p>
            <h3 className="mt-3 font-semibold">Support the system</h3>
            <p className="mt-2 text-sm leading-6 text-neutral-600">
              Track warranties, AMC schedules and maintenance activities.
            </p>
          </div>
        </div>
      </section>

      <section className="border-y border-neutral-200">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-6 py-16 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-3xl font-semibold tracking-tight">
              Ready to explore Solar360?
            </h2>
            <p className="mt-3 text-neutral-600">
              Create your own workspace and experience the platform.
            </p>
          </div>
          {user ? (
            <Link
              to="/app"
              className="inline-flex w-fit border border-black bg-black px-6 py-3 text-sm font-medium text-white hover:bg-neutral-800"
            >
              Open workspace
            </Link>
          ) : loading ? (
            <span className="text-sm text-neutral-500">Checking session...</span>
          ) : (
            <Link
              to="/register"
              className="inline-flex w-fit border border-black bg-black px-6 py-3 text-sm font-medium text-white hover:bg-neutral-800"
            >
              Request your free demo
            </Link>
          )}
        </div>
      </section>

      <footer className="mx-auto flex max-w-6xl flex-col gap-4 px-6 py-8 text-sm text-neutral-500 sm:flex-row sm:items-center sm:justify-between">
        <span className="font-semibold text-black">Solar360</span>
        <div className="flex flex-wrap gap-5">
          {user ? (
            <Link to="/app" className="hover:text-black">Open workspace</Link>
          ) : loading ? (
            <span>Checking session...</span>
          ) : (
            <>
              <Link to="/login" className="hover:text-black">Sign in</Link>
              <Link to="/register" className="hover:text-black">Request demo</Link>
            </>
          )}
          <span>Privacy · Terms</span>
        </div>
        <span>Solar EPC Management Platform</span>
      </footer>
    </main>
  )
}
