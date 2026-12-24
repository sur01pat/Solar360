import { useCallback, useEffect, useState } from "react"
import axios from "axios"

import { api } from "@/lib/api"
import { useAuth } from "@/contexts/useAuth"
import { PageHeader } from "@/components/shared/PageHeader"
import { DataTable } from "@/components/shared/DataTable"
import { EmptyState } from "@/components/shared/EmptyState"
import { ErrorBanner } from "@/components/shared/ErrorBanner"

interface Warehouse {
  id: string
  name: string
  address: string | null
  is_default: boolean
  is_active: boolean
  created_at: string
}

interface Material {
  id: string
  sku: string
  name: string
  category: string
  make: string | null
  model: string | null
  unit_of_measure: string
  is_serialized: boolean
  warranty_months: number | null
  is_active: boolean
}

interface StockBalance {
  id: string
  material_id: string
  warehouse_id: string
  quantity_on_hand: string
  quantity_allocated: string
}

interface MaterialSerial {
  id: string
  material_id: string
  warehouse_id: string | null
  serial_number: string
  warranty_start_date: string | null
  warranty_end_date: string | null
  status: string
}

interface StockMovement {
  id: string
  material_id: string
  source_warehouse_id: string | null
  destination_warehouse_id: string | null
  movement_type: string
  quantity: string
  reference: string | null
  notes: string | null
  created_at: string
}

type Tab = "overview" | "materials" | "warehouses" | "serials" | "movements"

function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === "string") return detail
    if (detail) return JSON.stringify(detail)
    return error.message
  }
  return error instanceof Error ? error.message : "An unexpected error occurred."
}

export default function InventoryManagementPage() {
  const { user } = useAuth()
  const isAdmin = user?.role === "tenant_admin"

  const [tab, setTab] = useState<Tab>("overview")
  const [warehouses, setWarehouses] = useState<Warehouse[]>([])
  const [materials, setMaterials] = useState<Material[]>([])
  const [balances, setBalances] = useState<StockBalance[]>([])
  const [serials, setSerials] = useState<MaterialSerial[]>([])
  const [movements, setMovements] = useState<StockMovement[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  const [warehouseForm, setWarehouseForm] = useState(false)
  const [warehouseName, setWarehouseName] = useState("")
  const [warehouseAddress, setWarehouseAddress] = useState("")

  const [materialForm, setMaterialForm] = useState(false)
  const [sku, setSku] = useState("")
  const [materialName, setMaterialName] = useState("")
  const [category, setCategory] = useState("")
  const [make, setMake] = useState("")
  const [model, setModel] = useState("")
  const [unit, setUnit] = useState("Nos")
  const [serialized, setSerialized] = useState(false)
  const [warrantyMonths, setWarrantyMonths] = useState("")

  const [receiptForm, setReceiptForm] = useState(false)
  const [receiptMaterial, setReceiptMaterial] = useState("")
  const [receiptWarehouse, setReceiptWarehouse] = useState("")
  const [receiptQuantity, setReceiptQuantity] = useState("1")
  const [receiptSerials, setReceiptSerials] = useState("")
  const [receiptReference, setReceiptReference] = useState("")
  const [receiptNotes, setReceiptNotes] = useState("")

  const [movementForm, setMovementForm] = useState(false)
  const [movementType, setMovementType] = useState<"issue" | "transfer">("issue")
  const [movementMaterial, setMovementMaterial] = useState("")
  const [movementSource, setMovementSource] = useState("")
  const [movementDestination, setMovementDestination] = useState("")
  const [movementQuantity, setMovementQuantity] = useState("1")
  const [movementSerials, setMovementSerials] = useState("")
  const [movementReference, setMovementReference] = useState("")
  const [movementNotes, setMovementNotes] = useState("")


  const loadInventory = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [w, m, b, s, t] = await Promise.all([
        api.get<Warehouse[]>("/api/v1/inventory/warehouses"),
        api.get<Material[]>("/api/v1/inventory/materials"),
        api.get<StockBalance[]>("/api/v1/inventory/stock-balances"),
        api.get<MaterialSerial[]>("/api/v1/inventory/serials"),
        api.get<StockMovement[]>("/api/v1/inventory/movements"),
      ])
      setWarehouses(w.data)
      setMaterials(m.data)
      setBalances(b.data)
      setSerials(s.data)
      setMovements(t.data)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    const timer = window.setTimeout(() => void loadInventory(), 0)
    return () => window.clearTimeout(timer)
  }, [loadInventory])

  async function createWarehouse(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!warehouseName.trim()) return
    setSaving(true)
    setError(null)
    setSuccess(null)
    try {
      await api.post("/api/v1/inventory/warehouses", {
        name: warehouseName.trim(),
        address: warehouseAddress.trim() || null,
        is_default: warehouses.length === 0,
      })
      setWarehouseName("")
      setWarehouseAddress("")
      setWarehouseForm(false)
      setSuccess("Warehouse created successfully.")
      await loadInventory()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function createMaterial(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!sku.trim() || !materialName.trim() || !category.trim()) return
    setSaving(true)
    setError(null)
    setSuccess(null)
    try {
      await api.post("/api/v1/inventory/materials", {
        sku: sku.trim(),
        name: materialName.trim(),
        category: category.trim(),
        make: make.trim() || null,
        model: model.trim() || null,
        unit_of_measure: unit.trim(),
        is_serialized: serialized,
        warranty_months: warrantyMonths === "" ? null : Number(warrantyMonths),
      })
      setSku("")
      setMaterialName("")
      setCategory("")
      setMake("")
      setModel("")
      setUnit("Nos")
      setSerialized(false)
      setWarrantyMonths("")
      setMaterialForm(false)
      setSuccess("Material created successfully.")
      await loadInventory()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function receiveGoods(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!receiptMaterial || !receiptWarehouse || Number(receiptQuantity) <= 0) return
    setSaving(true)
    setError(null)
    setSuccess(null)
    try {
      await api.post("/api/v1/inventory/receipts", {
        material_id: receiptMaterial,
        movement_type: "receipt",
        quantity: Number(receiptQuantity),
        destination_warehouse_id: receiptWarehouse,
        serial_numbers: receiptSerials
          .split("\n")
          .map((value) => value.trim())
          .filter(Boolean),
        reference: receiptReference.trim() || null,
        notes: receiptNotes.trim() || null,
      })
      setReceiptForm(false)
      setReceiptMaterial("")
      setReceiptWarehouse("")
      setReceiptQuantity("1")
      setReceiptSerials("")
      setReceiptReference("")
      setReceiptNotes("")
      setSuccess("Goods receipt recorded successfully.")
      await loadInventory()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function submitStockMovement(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!movementMaterial || !movementSource || Number(movementQuantity) <= 0) {
      setError("Select a material and source warehouse, and enter a valid quantity.")
      return
    }

    if (movementType === "transfer" && !movementDestination) {
      setError("Select a destination warehouse.")
      return
    }

    if (movementType === "transfer" && movementSource === movementDestination) {
      setError("Source and destination warehouses must be different.")
      return
    }

    setSaving(true)
    setError(null)
    setSuccess(null)

    try {
      await api.post("/api/v1/inventory/movements", {
        material_id: movementMaterial,
        movement_type: movementType,
        quantity: Number(movementQuantity),
        source_warehouse_id: movementSource,
        destination_warehouse_id:
          movementType === "transfer" ? movementDestination : null,
        serial_numbers: movementSerials
          .split("\\n")
          .map((value) => value.trim())
          .filter(Boolean),
        reference: movementReference.trim() || null,
        notes: movementNotes.trim() || null,
      })

      setMovementForm(false)
      setMovementMaterial("")
      setMovementSource("")
      setMovementDestination("")
      setMovementQuantity("1")
      setMovementSerials("")
      setMovementReference("")
      setMovementNotes("")
      setSuccess(
        movementType === "issue"
          ? "Stock issued successfully."
          : "Stock transferred successfully."
      )
      await loadInventory()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  const materialNameFor = (id: string) =>
    materials.find((item) => item.id === id)?.name ?? id

  const warehouseNameFor = (id: string | null) =>
    warehouses.find((item) => item.id === id)?.name ?? (id ? id : "—")

  const tabs: { id: Tab; label: string }[] = [
    { id: "overview", label: "Overview" },
    { id: "materials", label: "Materials" },
    { id: "warehouses", label: "Warehouses" },
    { id: "serials", label: "Serial numbers" },
    { id: "movements", label: "Movement history" },
  ]

  const balanceColumns = [
    { key: "material", label: "Material" },
    { key: "warehouse", label: "Warehouse" },
    { key: "onHand", label: "Quantity on hand" },
    { key: "allocated", label: "Quantity allocated" },
    { key: "available", label: "Available" },
  ]

  const balanceRows = balances.map((item) => ({
    id: item.id,
    material: materialNameFor(item.material_id),
    warehouse: warehouseNameFor(item.warehouse_id),
    onHand: item.quantity_on_hand,
    allocated: item.quantity_allocated,
    available: (
      Number(item.quantity_on_hand) - Number(item.quantity_allocated)
    ).toFixed(3),
  }))

  const materialColumns = [
    { key: "sku", label: "SKU" },
    { key: "name", label: "Material" },
    { key: "category", label: "Category" },
    { key: "make", label: "Make" },
    { key: "unit", label: "Unit" },
    { key: "serialized", label: "Serialized" },
    { key: "warranty", label: "Warranty (months)" },
  ]

  const materialRows = materials.map((item) => ({
    id: item.id,
    sku: item.sku,
    name: item.name,
    category: item.category,
    make: item.make ?? "—",
    unit: item.unit_of_measure,
    serialized: item.is_serialized ? "Yes" : "No",
    warranty: item.warranty_months ?? "—",
  }))

  const warehouseColumns = [
    { key: "name", label: "Warehouse" },
    { key: "address", label: "Address" },
    { key: "default", label: "Default" },
    { key: "status", label: "Status" },
  ]

  const warehouseRows = warehouses.map((item) => ({
    id: item.id,
    name: item.name,
    address: item.address ?? "—",
    default: item.is_default ? "Yes" : "No",
    status: item.is_active ? "Active" : "Inactive",
  }))

  const serialColumns = [
    { key: "serial", label: "Serial number" },
    { key: "material", label: "Material" },
    { key: "warehouse", label: "Warehouse" },
    { key: "status", label: "Status" },
    { key: "start", label: "Warranty start" },
    { key: "end", label: "Warranty end" },
  ]

  const serialRows = serials.map((item) => ({
    id: item.id,
    serial: item.serial_number,
    material: materialNameFor(item.material_id),
    warehouse: warehouseNameFor(item.warehouse_id),
    status: item.status,
    start: item.warranty_start_date ?? "—",
    end: item.warranty_end_date ?? "—",
  }))

  const movementColumns = [
    { key: "date", label: "Date" },
    { key: "type", label: "Movement" },
    { key: "material", label: "Material" },
    { key: "quantity", label: "Quantity" },
    { key: "source", label: "Source warehouse" },
    { key: "destination", label: "Destination warehouse" },
    { key: "reference", label: "Reference" },
  ]

  const movementRows = movements.map((item) => ({
    id: item.id,
    date: new Date(item.created_at).toLocaleString(),
    type: item.movement_type,
    material: materialNameFor(item.material_id),
    quantity: item.quantity,
    source: warehouseNameFor(item.source_warehouse_id),
    destination: warehouseNameFor(item.destination_warehouse_id),
    reference: item.reference ?? "—",
  }))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Material Management"
        description="Manage materials, warehouses, stock levels, serial numbers and goods receipts."
        actions={
          isAdmin ? (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => {
                  setWarehouseForm((value) => !value)
                  setMaterialForm(false)
                  setReceiptForm(false)
                }}
                className="rounded-md border px-3 py-2 text-sm hover:bg-accent"
              >
                Add warehouse
              </button>
              <button
                type="button"
                onClick={() => {
                  setMaterialForm((value) => !value)
                  setWarehouseForm(false)
                  setReceiptForm(false)
                }}
                className="rounded-md border px-3 py-2 text-sm hover:bg-accent"
              >
                Add material
              </button>
              <button
                type="button"
                onClick={() => {
                  setReceiptForm((value) => !value)
                  setWarehouseForm(false)
                  setMaterialForm(false)
                }}
                className="rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground hover:opacity-90"
              >
                Record goods receipt
              </button>
              <button
                type="button"
                onClick={() => {
                  setMovementType("issue")
                  setMovementForm(true)
                  setWarehouseForm(false)
                  setMaterialForm(false)
                  setReceiptForm(false)
                }}
                className="rounded-md border px-3 py-2 text-sm hover:bg-accent"
              >
                Issue stock
              </button>
              <button
                type="button"
                onClick={() => {
                  setMovementType("transfer")
                  setMovementForm(true)
                  setWarehouseForm(false)
                  setMaterialForm(false)
                  setReceiptForm(false)
                }}
                className="rounded-md border px-3 py-2 text-sm hover:bg-accent"
              >
                Transfer stock
              </button>
            </div>
          ) : undefined
        }
      />

      {error && <ErrorBanner message={error} />}
      {success && (
        <p role="status" className="rounded-md border border-green-600/30 bg-green-50 p-3 text-sm text-green-800">
          {success}
        </p>
      )}

      {isAdmin && warehouseForm && (
        <form onSubmit={createWarehouse} className="space-y-3 rounded-lg border p-4">
          <h2 className="font-semibold">Create warehouse</h2>
          <input required value={warehouseName} onChange={(e) => setWarehouseName(e.target.value)} placeholder="Warehouse name" className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
          <input value={warehouseAddress} onChange={(e) => setWarehouseAddress(e.target.value)} placeholder="Address (optional)" className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
          <button disabled={saving} className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground">{saving ? "Saving..." : "Save warehouse"}</button>
        </form>
      )}

      {isAdmin && materialForm && (
        <form onSubmit={createMaterial} className="grid gap-3 rounded-lg border p-4 sm:grid-cols-2">
          <h2 className="font-semibold sm:col-span-2">Create material</h2>
          <input required value={sku} onChange={(e) => setSku(e.target.value)} placeholder="SKU" className="rounded-md border bg-background px-3 py-2 text-sm" />
          <input required value={materialName} onChange={(e) => setMaterialName(e.target.value)} placeholder="Material name" className="rounded-md border bg-background px-3 py-2 text-sm" />
          <input required value={category} onChange={(e) => setCategory(e.target.value)} placeholder="Category" className="rounded-md border bg-background px-3 py-2 text-sm" />
          <input value={make} onChange={(e) => setMake(e.target.value)} placeholder="Make (optional)" className="rounded-md border bg-background px-3 py-2 text-sm" />
          <input value={model} onChange={(e) => setModel(e.target.value)} placeholder="Model (optional)" className="rounded-md border bg-background px-3 py-2 text-sm" />
          <input required value={unit} onChange={(e) => setUnit(e.target.value)} placeholder="Unit of measure" className="rounded-md border bg-background px-3 py-2 text-sm" />
          <input type="number" min="0" value={warrantyMonths} onChange={(e) => setWarrantyMonths(e.target.value)} placeholder="Warranty months (optional)" className="rounded-md border bg-background px-3 py-2 text-sm" />
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={serialized} onChange={(e) => setSerialized(e.target.checked)} />
            Track individual serial numbers
          </label>
          <div className="sm:col-span-2">
            <button disabled={saving} className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground">{saving ? "Saving..." : "Save material"}</button>
          </div>
        </form>
      )}

      {isAdmin && movementForm && (
        <form onSubmit={submitStockMovement} className="grid gap-3 rounded-lg border p-4 sm:grid-cols-2">
          <h2 className="font-semibold sm:col-span-2">
            {movementType === "issue" ? "Issue stock" : "Transfer stock"}
          </h2>

          <select required value={movementMaterial} onChange={(e) => setMovementMaterial(e.target.value)} className="rounded-md border bg-background px-3 py-2 text-sm">
            <option value="">Select material</option>
            {materials.filter((item) => item.is_active).map((item) => (
              <option key={item.id} value={item.id}>{item.sku} — {item.name}</option>
            ))}
          </select>

          <select required value={movementSource} onChange={(e) => setMovementSource(e.target.value)} className="rounded-md border bg-background px-3 py-2 text-sm">
            <option value="">Select source warehouse</option>
            {warehouses.filter((item) => item.is_active).map((item) => (
              <option key={item.id} value={item.id}>{item.name}</option>
            ))}
          </select>

          {movementType === "transfer" && (
            <select required value={movementDestination} onChange={(e) => setMovementDestination(e.target.value)} className="rounded-md border bg-background px-3 py-2 text-sm">
              <option value="">Select destination warehouse</option>
              {warehouses.filter((item) => item.is_active && item.id !== movementSource).map((item) => (
                <option key={item.id} value={item.id}>{item.name}</option>
              ))}
            </select>
          )}

          <input required type="number" min="0.001" step="0.001" value={movementQuantity} onChange={(e) => setMovementQuantity(e.target.value)} placeholder="Quantity" className="rounded-md border bg-background px-3 py-2 text-sm" />

          {materials.find((item) => item.id === movementMaterial)?.is_serialized && (
            <textarea value={movementSerials} onChange={(e) => setMovementSerials(e.target.value)} placeholder="Enter one serial number per unit, one per line" rows={4} className="rounded-md border bg-background px-3 py-2 text-sm sm:col-span-2" />
          )}

          <input value={movementReference} onChange={(e) => setMovementReference(e.target.value)} placeholder="Reference (optional)" className="rounded-md border bg-background px-3 py-2 text-sm" />

          <textarea value={movementNotes} onChange={(e) => setMovementNotes(e.target.value)} placeholder="Notes (optional)" rows={2} className="rounded-md border bg-background px-3 py-2 text-sm sm:col-span-2" />

          <div className="flex gap-2 sm:col-span-2">
            <button type="submit" disabled={saving} className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground">
              {saving ? "Saving..." : movementType === "issue" ? "Confirm issue" : "Confirm transfer"}
            </button>
            <button type="button" disabled={saving} onClick={() => setMovementForm(false)} className="rounded-md border px-4 py-2 text-sm hover:bg-accent">
              Cancel
            </button>
          </div>
        </form>
      )}

      {isAdmin && receiptForm && (
        <form onSubmit={receiveGoods} className="grid gap-3 rounded-lg border p-4 sm:grid-cols-2">
          <h2 className="font-semibold sm:col-span-2">Record goods receipt</h2>
          <select required value={receiptMaterial} onChange={(e) => setReceiptMaterial(e.target.value)} className="rounded-md border bg-background px-3 py-2 text-sm">
            <option value="">Select material</option>
            {materials.map((item) => <option key={item.id} value={item.id}>{item.sku} — {item.name}</option>)}
          </select>
          <select required value={receiptWarehouse} onChange={(e) => setReceiptWarehouse(e.target.value)} className="rounded-md border bg-background px-3 py-2 text-sm">
            <option value="">Select destination warehouse</option>
            {warehouses.filter((item) => item.is_active).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
          <input required type="number" min="0.001" step="0.001" value={receiptQuantity} onChange={(e) => setReceiptQuantity(e.target.value)} placeholder="Quantity" className="rounded-md border bg-background px-3 py-2 text-sm" />
          <input value={receiptReference} onChange={(e) => setReceiptReference(e.target.value)} placeholder="Receipt reference" className="rounded-md border bg-background px-3 py-2 text-sm" />
          {materials.find((item) => item.id === receiptMaterial)?.is_serialized && (
            <textarea value={receiptSerials} onChange={(e) => setReceiptSerials(e.target.value)} placeholder="Enter one serial number per line" rows={4} className="rounded-md border bg-background px-3 py-2 text-sm sm:col-span-2" />
          )}
          <textarea value={receiptNotes} onChange={(e) => setReceiptNotes(e.target.value)} placeholder="Notes (optional)" rows={2} className="rounded-md border bg-background px-3 py-2 text-sm sm:col-span-2" />
          <div className="sm:col-span-2">
            <button disabled={saving} className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground">{saving ? "Saving..." : "Submit goods receipt"}</button>
          </div>
        </form>
      )}

      <nav aria-label="Inventory sections" className="flex flex-wrap gap-2 border-b pb-3">
        {tabs.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            aria-current={tab === item.id ? "page" : undefined}
            className={`rounded-md px-3 py-2 text-sm ${tab === item.id ? "bg-primary text-primary-foreground" : "border hover:bg-accent"}`}
          >
            {item.label}
          </button>
        ))}
      </nav>

      {loading ? (
        <p className="py-8 text-sm text-muted-foreground">Loading inventory...</p>
      ) : (
        <>
          {tab === "overview" && (
            <div className="space-y-5">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {[
                  ["Materials", materials.length],
                  ["Warehouses", warehouses.length],
                  ["Stock records", balances.length],
                  ["Serial numbers", serials.length],
                ].map(([label, value]) => (
                  <div key={String(label)} className="rounded-lg border p-4">
                    <p className="text-sm text-muted-foreground">{label}</p>
                    <p className="mt-2 text-2xl font-semibold">{value}</p>
                  </div>
                ))}
              </div>
              <h2 className="text-lg font-semibold">Current stock</h2>
              {balanceRows.length ? (
                <DataTable columns={balanceColumns} rows={balanceRows} rowKey="id" />
              ) : (
                <EmptyState title="No stock balances" description="Stock balances will appear after goods are received." />
              )}
            </div>
          )}

          {tab === "materials" && (
            materialRows.length ? (
              <DataTable columns={materialColumns} rows={materialRows} rowKey="id" />
            ) : (
              <EmptyState title="No materials" description="Create a material to start managing inventory." />
            )
          )}

          {tab === "warehouses" && (
            warehouseRows.length ? (
              <DataTable columns={warehouseColumns} rows={warehouseRows} rowKey="id" />
            ) : (
              <EmptyState title="No warehouses" description="Create a warehouse to receive and store materials." />
            )
          )}

          {tab === "serials" && (
            serialRows.length ? (
              <DataTable columns={serialColumns} rows={serialRows} rowKey="id" />
            ) : (
              <EmptyState title="No serial numbers" description="Serialised material records will appear after goods receipts." />
            )
          )}

          {tab === "movements" && (
            movementRows.length ? (
              <DataTable columns={movementColumns} rows={movementRows} rowKey="id" />
            ) : (
              <EmptyState title="No stock movements" description="Goods receipts and other inventory movements will appear here." />
            )
          )}
        </>
      )}

      <div className="flex justify-end">
        <button type="button" onClick={() => void loadInventory()} disabled={loading} className="rounded-md border px-3 py-2 text-sm hover:bg-accent">
          Refresh inventory
        </button>
      </div>
    </div>
  )
}
