import { useCallback, useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import axios from "axios"

import { api } from "@/lib/api"
import { PageHeader } from "@/components/shared/PageHeader"
import { CsvExportButton } from "@/components/shared/CsvExportButton"
import { DataTable } from "@/components/shared/DataTable"
import { EmptyState } from "@/components/shared/EmptyState"
import { ErrorBanner } from "@/components/shared/ErrorBanner"
import { SiteMapPicker } from "@/components/shared/SiteMapPicker"
import { useAuth } from "@/contexts/useAuth"

interface Site {
  id: string
  customer_id: string
  address: string
  latitude: number | null
  longitude: number | null
  attributes: Record<string, unknown>
  created_at: string
}

interface Customer {
  id: string
  name: string
  email: string | null
  phone: string | null
  billing_address: string | null
  created_at: string
  site_count?: number
  sites?: Site[]
}

type CustomerTab = "sites" | "projects"

function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === "string") return detail
    if (detail) return JSON.stringify(detail)
    return error.message
  }
  return error instanceof Error ? error.message : "An unexpected error occurred."
}

function mapThumbnailUrl(site: Site): string | null {
  const key = import.meta.env.VITE_GOOGLE_MAPS_API_KEY
  if (!key || site.latitude === null || site.longitude === null) return null

  const params = new URLSearchParams({
    center: `${site.latitude},${site.longitude}`,
    zoom: "15",
    size: "600x300",
    scale: "2",
    markers: `color:red|${site.latitude},${site.longitude}`,
    key,
  })

  return `https://maps.googleapis.com/maps/api/staticmap?${params.toString()}`
}

export default function CustomerManagementPage() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const [customers, setCustomers] = useState<Customer[]>([])
  const [selectedCustomer, setSelectedCustomer] = useState<Customer | null>(null)
  const [activeTab, setActiveTab] = useState<CustomerTab>("sites")
  const [loading, setLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [siteFormOpen, setSiteFormOpen] = useState(false)
  const [siteAddress, setSiteAddress] = useState("")
  const [latitude, setLatitude] = useState<number | null>(null)
  const [longitude, setLongitude] = useState<number | null>(null)

  const loadCustomers = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const response = await api.get<Customer[]>("/api/v1/customers/")
      setCustomers(response.data)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    const timer = window.setTimeout(() => void loadCustomers(), 0)
    return () => window.clearTimeout(timer)
  }, [loadCustomers])

  async function openCustomer(customer: Customer) {
    setSelectedCustomer(customer)
    setActiveTab("sites")
    setDetailLoading(true)
    setError(null)
    try {
      const response = await api.get<Customer>(`/api/v1/customers/${customer.id}`)
      setSelectedCustomer(response.data)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setDetailLoading(false)
    }
  }

  function closeCustomer() {
    setSelectedCustomer(null)
    setSiteFormOpen(false)
    setSiteAddress("")
    setLatitude(null)
    setLongitude(null)
  }

  function openSiteForm() {
    setSiteAddress("")
    setLatitude(null)
    setLongitude(null)
    setSiteFormOpen(true)
  }

  async function addSite(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selectedCustomer || !siteAddress.trim()) return

    setSaving(true)
    setError(null)
    try {
      await api.post(`/api/v1/customers/${selectedCustomer.id}/sites`, {
        address: siteAddress.trim(),
        latitude,
        longitude,
      })

      const response = await api.get<Customer>(
        `/api/v1/customers/${selectedCustomer.id}`,
      )
      setSelectedCustomer(response.data)
      setSiteFormOpen(false)
      setSiteAddress("")
      setLatitude(null)
      setLongitude(null)
      await loadCustomers()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  const columns = [
    { key: "name", label: "Customer" },
    { key: "email", label: "Email" },
    { key: "phone", label: "Phone" },
    { key: "sites", label: "Sites" },
    { key: "created", label: "Created" },
  ]

  const rows = customers.map((customer) => ({
    id: customer.id,
    name: (
      <button
        type="button"
        onClick={() => void openCustomer(customer)}
        className="font-medium text-primary hover:underline"
      >
        {customer.name}
      </button>
    ),
    email: customer.email || "—",
    phone: customer.phone || "—",
    sites: customer.site_count ?? 0,
    created: new Date(customer.created_at).toLocaleDateString(),
  }))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Customers"
        description="Manage customers and their site records."
      actions={<CsvExportButton resource="customers" />}
      />

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <p className="py-8 text-sm text-muted-foreground">Loading customers...</p>
      ) : customers.length === 0 ? (
        <EmptyState
          title="No customers yet"
          description="Customers will appear here when qualified or won leads are converted."
        />
      ) : (
        <DataTable columns={columns} rows={rows} rowKey="id" />
      )}

      {selectedCustomer && (
        <div className="fixed inset-0 z-40 overflow-y-auto bg-black/50 p-4">
          <section className="mx-auto my-4 max-w-5xl rounded-xl border bg-background p-6 shadow-xl">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-2xl font-semibold">
                  {selectedCustomer.name}
                </h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Customer details
                </p>
              </div>
              <button
                type="button"
                onClick={closeCustomer}
                className="rounded-md border px-3 py-2 text-sm"
              >
                Close
              </button>
            </div>

            {detailLoading ? (
              <p className="py-10 text-sm text-muted-foreground">
                Loading customer details...
              </p>
            ) : (
              <>
                <section className="mt-6 grid gap-4 rounded-lg border p-4 text-sm sm:grid-cols-2">
                  <div>
                    <p className="text-muted-foreground">Email</p>
                    <p>{selectedCustomer.email || "—"}</p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Phone</p>
                    <p>{selectedCustomer.phone || "—"}</p>
                  </div>
                  <div className="sm:col-span-2">
                    <p className="text-muted-foreground">Billing address</p>
                    <p className="whitespace-pre-wrap">
                      {selectedCustomer.billing_address || "—"}
                    </p>
                  </div>
                </section>

                <div className="mt-6 flex gap-2 border-b">
                  <button
                    type="button"
                    onClick={() => setActiveTab("sites")}
                    className={`border-b-2 px-4 py-2 text-sm ${
                      activeTab === "sites"
                        ? "border-primary font-semibold text-primary"
                        : "border-transparent text-muted-foreground"
                    }`}
                  >
                    Sites ({selectedCustomer.sites?.length ?? 0})
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveTab("projects")}
                    className={`border-b-2 px-4 py-2 text-sm ${
                      activeTab === "projects"
                        ? "border-primary font-semibold text-primary"
                        : "border-transparent text-muted-foreground"
                    }`}
                  >
                    Projects
                  </button>
                </div>

                {activeTab === "sites" && (
                  <div className="space-y-4 pt-5">
                    <div className="flex items-center justify-between gap-3">
                      <h3 className="font-semibold">Customer sites</h3>
                      <button
                        type="button"
                        onClick={openSiteForm}
                        className="rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground"
                      >
                        Add Site
                      </button>
                    </div>

                    {siteFormOpen && (
                      <form
                        onSubmit={(event) => void addSite(event)}
                        className="space-y-4 rounded-lg border p-4"
                      >
                        <h4 className="font-semibold">New site</h4>
                        <div>
                          <label
                            htmlFor="site-address"
                            className="mb-1 block text-sm"
                          >
                            Site address
                          </label>
                          <textarea
                            id="site-address"
                            required
                            rows={2}
                            value={siteAddress}
                            onChange={(event) => setSiteAddress(event.target.value)}
                            className="w-full rounded-md border bg-background px-3 py-2 text-sm"
                          />
                        </div>
                        <div>
                          <p className="mb-2 text-sm font-medium">
                            Site location
                          </p>
                          <SiteMapPicker
                            latitude={latitude}
                            longitude={longitude}
                            onChange={(lat, lng) => {
                              setLatitude(lat)
                              setLongitude(lng)
                            }}
                          />
                        </div>
                        <div className="flex justify-end gap-2">
                          <button
                            type="button"
                            onClick={() => setSiteFormOpen(false)}
                            className="rounded-md border px-3 py-2 text-sm"
                          >
                            Cancel
                          </button>
                          <button
                            type="submit"
                            disabled={saving}
                            className="rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground disabled:opacity-50"
                          >
                            {saving ? "Saving..." : "Save Site"}
                          </button>
                        </div>
                      </form>
                    )}

                    {!selectedCustomer.sites?.length ? (
                      <EmptyState
                        title="No sites recorded"
                        description="Add a site to this customer."
                      />
                    ) : (
                      <div className="grid gap-4 md:grid-cols-2">
                        {selectedCustomer.sites.map((site) => {
                          const thumbnail = mapThumbnailUrl(site)
                          return (
                            <article
                              key={site.id}
                              className="overflow-hidden rounded-lg border"
                            >
                              {thumbnail ? (
                                <img
                                  src={thumbnail}
                                  alt={`Map showing site at ${site.address}`}
                                  className="h-40 w-full object-cover"
                                />
                              ) : (
                                <div className="flex h-40 items-center justify-center bg-muted text-sm text-muted-foreground">
                                  Map coordinates not recorded
                                </div>
                              )}
                              <div className="p-4">
                                <h4 className="font-semibold">Site address</h4>
                                <p className="mt-1 whitespace-pre-wrap text-sm text-muted-foreground">
                                  {site.address}
                                </p>
                                {site.latitude !== null &&
                                  site.longitude !== null && (
                                    <p className="mt-2 text-xs text-muted-foreground">
                                      {site.latitude.toFixed(6)},{" "}
                                      {site.longitude.toFixed(6)}
                                    </p>
                                  )}
                                {["tenant_admin", "sales"].includes(user?.role ?? "") && (
                                  <button
                                    type="button"
                                    onClick={() =>
                                      navigate("/app/proposals/new", {
                                        state: {
                                          customerId: selectedCustomer.id,
                                          siteId: site.id,
                                        },
                                      })
                                    }
                                    className="mt-4 w-full rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground"
                                  >
                                    Create Proposal
                                  </button>
                                )}
                              </div>
                            </article>
                          )
                        })}
                      </div>
                    )}
                  </div>
                )}

                {activeTab === "projects" && (
                  <div className="pt-5">
                    <EmptyState
                      title="No projects available"
                      description="Projects will appear here when project management is implemented."
                    />
                  </div>
                )}
              </>
            )}
          </section>
        </div>
      )}
    </div>
  )
}
