import { useCallback, useEffect, useState } from "react"
import axios from "axios"

import { api } from "@/lib/api"
import { useAuth } from "@/contexts/useAuth"
import { PageHeader } from "@/components/shared/PageHeader"
import { CsvExportButton } from "@/components/shared/CsvExportButton"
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

type Supplier = {
  id: string
  name: string
  contact_person: string | null
  email: string | null
  phone: string | null
  address: string | null
  is_active: boolean
  created_at: string
}

interface AllocationProject {
  id: string
  project_number: string
  name: string
  status: string
}

interface ProjectStockAllocation {
  id: string
  project_id: string
  material_id: string
  warehouse_id: string
  quantity_allocated: string
  quantity_issued: string
  quantity_released: string
  status: string
  serial_ids: string[]
  created_at: string
}

interface SupplierItem {
  id: string
  supplier_id: string
  material_id: string
  supplier_sku: string | null
  unit_cost: string | number | null
  currency: string | null
  lead_time_days: number | null
  created_at: string
}

type Tab = "overview" | "materials" | "warehouses" | "serials" | "movements" | "suppliers" | "allocations"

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
  const [materialSuppliers, setMaterialSuppliers] = useState<Record<string, string[]>>({})
  const [balances, setBalances] = useState<StockBalance[]>([])
  const [serials, setSerials] = useState<MaterialSerial[]>([])
  const [movements, setMovements] = useState<StockMovement[]>([])
  const [allocationProjects, setAllocationProjects] = useState<AllocationProject[]>([])
  const [allocations, setAllocations] = useState<ProjectStockAllocation[]>([])
  const [allocationProjectId, setAllocationProjectId] = useState("")
  const [allocationLoading, setAllocationLoading] = useState(false)
  const [allocationError, setAllocationError] = useState<string | null>(null)
  const canManageAllocations = ["tenant_admin", "project_manager"].includes(user?.role ?? "")
  const [allocationFormOpen, setAllocationFormOpen] = useState(false)
  const [newAllocationProject, setNewAllocationProject] = useState("")
  const [newAllocationMaterial, setNewAllocationMaterial] = useState("")
  const [newAllocationWarehouse, setNewAllocationWarehouse] = useState("")
  const [newAllocationQuantity, setNewAllocationQuantity] = useState("1")
  const [newAllocationSerialIds, setNewAllocationSerialIds] = useState<string[]>([])
  const [allocationActionId, setAllocationActionId] = useState("")
  const [allocationActionType, setAllocationActionType] = useState<"issue" | "release">("issue")
  const [allocationActionQuantity, setAllocationActionQuantity] = useState("1")
  const [allocationActionSerialIds, setAllocationActionSerialIds] = useState<string[]>([])
  const [suppliers, setSuppliers] = useState<Supplier[]>([])
  const [supplierLoading, setSupplierLoading] = useState(false)
  const [supplierError, setSupplierError] = useState<string | null>(null)
  const [supplierSearch, setSupplierSearch] = useState("")
  const [supplierForm, setSupplierForm] = useState(false)
  const [editingSupplierId, setEditingSupplierId] = useState<string | null>(null)
  const [supplierName, setSupplierName] = useState("")
  const [supplierContact, setSupplierContact] = useState("")
  const [supplierEmail, setSupplierEmail] = useState("")
  const [supplierPhone, setSupplierPhone] = useState("")
  const [supplierAddress, setSupplierAddress] = useState("")

  const [supplierItems, setSupplierItems] = useState<SupplierItem[]>([])
  const [supplierItemsSupplier, setSupplierItemsSupplier] = useState<Supplier | null>(null)
  const [supplierItemsLoading, setSupplierItemsLoading] = useState(false)
  const [supplierItemsError, setSupplierItemsError] = useState<string | null>(null)
  const [supplierItemForm, setSupplierItemForm] = useState(false)
  const [editingSupplierItemId, setEditingSupplierItemId] = useState<string | null>(null)
  const [supplierItemMaterialId, setSupplierItemMaterialId] = useState("")
  const [supplierItemSku, setSupplierItemSku] = useState("")
  const [supplierItemCost, setSupplierItemCost] = useState("")
  const [supplierItemCurrency, setSupplierItemCurrency] = useState("INR")
  const [supplierItemLeadTime, setSupplierItemLeadTime] = useState("")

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


  useEffect(() => {
    let active = true

    async function loadMaterialSuppliers() {
      try {
        const supplierResponse = await api.get<Supplier[]>("/api/v1/inventory/suppliers")
        const activeSuppliers = supplierResponse.data.filter((supplier) => supplier.is_active)

        const associationResponses = await Promise.all(
          activeSuppliers.map(async (supplier) => {
            const response = await api.get<SupplierItem[]>(
              `/api/v1/inventory/suppliers/${supplier.id}/items`
            )
            return response.data.map((item) => ({
              materialId: item.material_id,
              supplierName: supplier.name,
            }))
          })
        )

        if (!active) return

        const lookup: Record<string, string[]> = {}
        for (const association of associationResponses.flat()) {
          const names = lookup[association.materialId] ?? []
          if (!names.includes(association.supplierName)) {
            names.push(association.supplierName)
          }
          lookup[association.materialId] = names
        }
        setMaterialSuppliers(lookup)
      } catch (cause) {
        if (active) {
          console.error("Unable to load material supplier associations:", cause)
        }
      }
    }

    void loadMaterialSuppliers()

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (tab !== "suppliers") return

    let active = true

    async function loadSuppliers() {
      setSupplierLoading(true)
      setSupplierError(null)

      try {
        const response = await api.get<Supplier[]>("/api/v1/inventory/suppliers")
        if (active) setSuppliers(response.data)
      } catch (cause) {
        if (active) setSupplierError(errorMessage(cause))
      } finally {
        if (active) setSupplierLoading(false)
      }
    }

    void loadSuppliers()

    return () => {
      active = false
    }
  }, [tab])

  useEffect(() => {
    if (tab !== "allocations") return

    let active = true

    async function loadAllocations() {
      setAllocationLoading(true)
      setAllocationError(null)

      try {
        const [projectResponse, allocationResponse] = await Promise.all([
          api.get<AllocationProject[]>("/api/v1/projects"),
          api.get<ProjectStockAllocation[]>("/api/v1/inventory/allocations", {
            params: allocationProjectId
              ? { project_id: allocationProjectId }
              : {},
          }),
        ])

        if (!active) return
        setAllocationProjects(projectResponse.data)
        setAllocations(allocationResponse.data)
      } catch (cause) {
        if (active) setAllocationError(errorMessage(cause))
      } finally {
        if (active) setAllocationLoading(false)
      }
    }

    void loadAllocations()

    return () => {
      active = false
    }
  }, [tab, allocationProjectId])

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

  async function createSupplier(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!supplierName.trim()) return

    setSaving(true)
    setError(null)
    setSuccess(null)
    setSupplierError(null)

    try {
      await api.post("/api/v1/inventory/suppliers", {
        name: supplierName.trim(),
        contact_person: supplierContact.trim() || null,
        email: supplierEmail.trim() || null,
        phone: supplierPhone.trim() || null,
        address: supplierAddress.trim() || null,
      })

      const response = await api.get<Supplier[]>("/api/v1/inventory/suppliers")
      setSuppliers(response.data)

      closeSupplierForm()
      setSuccess("Supplier created successfully.")
    } catch (cause) {
      setSupplierError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  function openSupplierEdit(supplier: Supplier) {
    setEditingSupplierId(supplier.id)
    setSupplierName(supplier.name)
    setSupplierContact(supplier.contact_person ?? "")
    setSupplierEmail(supplier.email ?? "")
    setSupplierPhone(supplier.phone ?? "")
    setSupplierAddress(supplier.address ?? "")
    setSupplierError(null)
    setSupplierForm(true)
  }

  function closeSupplierForm() {
    setSupplierForm(false)
    setEditingSupplierId(null)
    setSupplierName("")
    setSupplierContact("")
    setSupplierEmail("")
    setSupplierPhone("")
    setSupplierAddress("")
    setSupplierError(null)
  }

  async function updateSupplier(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!editingSupplierId || !supplierName.trim()) return

    setSaving(true)
    setSupplierError(null)
    setSuccess(null)

    try {
      await api.patch(`/api/v1/inventory/suppliers/${editingSupplierId}`, {
        name: supplierName.trim(),
        contact_person: supplierContact.trim() || null,
        email: supplierEmail.trim() || null,
        phone: supplierPhone.trim() || null,
        address: supplierAddress.trim() || null,
      })

      const response = await api.get<Supplier[]>("/api/v1/inventory/suppliers")
      setSuppliers(response.data)
      closeSupplierForm()
      setSuccess("Supplier updated successfully.")
    } catch (cause) {
      setSupplierError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function toggleSupplierStatus(supplier: Supplier) {
    const action = supplier.is_active ? "deactivate" : "activate"
    if (!window.confirm(`Are you sure you want to ${action} ${supplier.name}?`)) return

    setSaving(true)
    setSupplierError(null)
    setSuccess(null)

    try {
      await api.patch(`/api/v1/inventory/suppliers/${supplier.id}`, {
        is_active: !supplier.is_active,
      })

      const response = await api.get<Supplier[]>("/api/v1/inventory/suppliers")
      setSuppliers(response.data)
      setSuccess(`Supplier ${action}d successfully.`)
    } catch (cause) {
      setSupplierError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function loadSupplierItems(supplier: Supplier) {
    setSupplierItemsSupplier(supplier)
    setSupplierItemsLoading(true)
    setSupplierItemsError(null)
    setSupplierItemForm(false)
    setEditingSupplierItemId(null)

    try {
      const response = await api.get<SupplierItem[]>(
        `/api/v1/inventory/suppliers/${supplier.id}/items`
      )
      setSupplierItems(response.data)
    } catch (cause) {
      setSupplierItemsError(errorMessage(cause))
    } finally {
      setSupplierItemsLoading(false)
    }
  }

  function closeSupplierItems() {
    setSupplierItemsSupplier(null)
    setSupplierItems([])
    setSupplierItemsError(null)
    setSupplierItemForm(false)
    setEditingSupplierItemId(null)
  }

  function openSupplierItemCreate() {
    setEditingSupplierItemId(null)
    setSupplierItemMaterialId("")
    setSupplierItemSku("")
    setSupplierItemCost("")
    setSupplierItemCurrency("INR")
    setSupplierItemLeadTime("")
    setSupplierItemsError(null)
    setSupplierItemForm(true)
  }

  function openSupplierItemEdit(item: SupplierItem) {
    setEditingSupplierItemId(item.id)
    setSupplierItemMaterialId(item.material_id)
    setSupplierItemSku(item.supplier_sku ?? "")
    setSupplierItemCost(item.unit_cost == null ? "" : String(item.unit_cost))
    setSupplierItemCurrency(item.currency ?? "INR")
    setSupplierItemLeadTime(
      item.lead_time_days == null ? "" : String(item.lead_time_days)
    )
    setSupplierItemsError(null)
    setSupplierItemForm(true)
  }

  async function saveSupplierItem(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!supplierItemsSupplier) return
    if (!editingSupplierItemId && !supplierItemMaterialId) return

    const payload = {
      ...(editingSupplierItemId ? {} : { material_id: supplierItemMaterialId }),
      supplier_sku: supplierItemSku.trim() || null,
      unit_cost: supplierItemCost.trim() ? Number(supplierItemCost) : null,
      currency: supplierItemCurrency.trim().toUpperCase(),
      lead_time_days: supplierItemLeadTime.trim()
        ? Number(supplierItemLeadTime)
        : null,
    }

    if (payload.unit_cost !== null && (!Number.isFinite(payload.unit_cost) || payload.unit_cost <= 0)) {
      setSupplierItemsError("Unit cost must be greater than zero.")
      return
    }
    if (payload.lead_time_days !== null && (!Number.isInteger(payload.lead_time_days) || payload.lead_time_days < 0)) {
      setSupplierItemsError("Lead time must be a whole number of zero or more days.")
      return
    }
    if (!/^[A-Z]{3}$/.test(payload.currency)) {
      setSupplierItemsError("Enter a valid three-letter currency code, such as INR.")
      return
    }

    setSaving(true)
    setSupplierItemsError(null)
    setSuccess(null)

    try {
      if (editingSupplierItemId) {
        await api.patch(
          `/api/v1/inventory/suppliers/${supplierItemsSupplier.id}/items/${editingSupplierItemId}`,
          payload
        )
      } else {
        await api.post(
          `/api/v1/inventory/suppliers/${supplierItemsSupplier.id}/items`,
          payload
        )
      }

      const response = await api.get<SupplierItem[]>(
        `/api/v1/inventory/suppliers/${supplierItemsSupplier.id}/items`
      )
      setSupplierItems(response.data)
      setSupplierItemForm(false)
      setEditingSupplierItemId(null)
      setSuccess(
        editingSupplierItemId
          ? "Supplier material updated successfully."
          : "Material linked to supplier successfully."
      )
    } catch (cause) {
      setSupplierItemsError(errorMessage(cause))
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

  async function refreshAllocations() {
    const response = await api.get<ProjectStockAllocation[]>(
      "/api/v1/inventory/allocations",
      { params: allocationProjectId ? { project_id: allocationProjectId } : {} }
    )
    setAllocations(response.data)
  }

  async function submitProjectAllocation(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()

    const material = materials.find((item) => item.id === newAllocationMaterial)
    const quantity = Number(newAllocationQuantity)

    if (!newAllocationProject || !material || !newAllocationWarehouse ||
        !Number.isFinite(quantity) || quantity <= 0) {
      setAllocationError("Select a project, material, warehouse and valid quantity.")
      return
    }

    if (material.is_serialized && newAllocationSerialIds.length !== quantity) {
      setAllocationError("Select exactly one available serial number for each unit.")
      return
    }

    setSaving(true)
    setAllocationError(null)
    setSuccess(null)

    try {
      await api.post(
        `/api/v1/inventory/projects/${newAllocationProject}/allocations`,
        {
          material_id: newAllocationMaterial,
          warehouse_id: newAllocationWarehouse,
          quantity,
          ...(material.is_serialized ? { serial_ids: newAllocationSerialIds } : {}),
        }
      )

      setAllocationFormOpen(false)
      setNewAllocationProject("")
      setNewAllocationMaterial("")
      setNewAllocationWarehouse("")
      setNewAllocationQuantity("1")
      setNewAllocationSerialIds([])
      await refreshAllocations()
      await loadInventory()
      setSuccess("Project stock allocation created successfully.")
    } catch (cause) {
      setAllocationError(errorMessage(cause))
    } finally {
      setSaving(false)
    }
  }

  async function submitAllocationAction(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()

    const allocation = allocations.find((item) => item.id === allocationActionId)
    const material = allocation
      ? materials.find((item) => item.id === allocation.material_id)
      : undefined
    const quantity = Number(allocationActionQuantity)
    const remaining = allocation
      ? Number(allocation.quantity_allocated) -
        Number(allocation.quantity_issued) -
        Number(allocation.quantity_released)
      : 0

    if (!allocation || !Number.isFinite(quantity) || quantity <= 0 || quantity > remaining) {
      setAllocationError("Select an allocation and enter a valid quantity within its remaining balance.")
      return
    }

    if (material?.is_serialized && allocationActionSerialIds.length !== quantity) {
      setAllocationError("Select exactly one allocated serial number for each unit.")
      return
    }

    setSaving(true)
    setAllocationError(null)
    setSuccess(null)

    try {
      await api.post(
        `/api/v1/inventory/allocations/${allocation.id}/${allocationActionType}`,
        {
          quantity,
          ...(material?.is_serialized
            ? { serial_ids: allocationActionSerialIds }
            : {}),
        }
      )

      setAllocationActionId("")
      setAllocationActionQuantity("1")
      setAllocationActionSerialIds([])
      await refreshAllocations()
      await loadInventory()
      setSuccess(
        allocationActionType === "issue"
          ? "Allocated stock issued successfully."
          : "Unissued allocated stock released successfully."
      )
    } catch (cause) {
      setAllocationError(errorMessage(cause))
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
    { id: "suppliers", label: "Suppliers" },
    { id: "allocations", label: "Project Allocations" },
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
    { key: "suppliers", label: "Supplier(s)" },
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
    suppliers: (materialSuppliers[item.id] ?? []).join(", ") || "Not associated",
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

  const allocationRows = allocations.map((item) => {
    const project = allocationProjects.find((entry) => entry.id === item.project_id)
    const remaining =
      Number(item.quantity_allocated) -
      Number(item.quantity_issued) -
      Number(item.quantity_released)

    return {
      id: item.id,
      project: project
        ? `${project.project_number} — ${project.name}`
        : item.project_id,
      material: materialNameFor(item.material_id),
      warehouse: warehouseNameFor(item.warehouse_id),
      allocated: item.quantity_allocated,
      issued: item.quantity_issued,
      released: item.quantity_released,
      remaining: remaining.toFixed(3),
      status: item.status,
      serials: item.serial_ids.length ? item.serial_ids.join(", ") : "—",
    }
  })

  const allocationColumns = [
    { key: "project", label: "Project" },
    { key: "material", label: "Material" },
    { key: "warehouse", label: "Warehouse" },
    { key: "allocated", label: "Allocated" },
    { key: "issued", label: "Issued" },
    { key: "released", label: "Released" },
    { key: "remaining", label: "Remaining" },
    { key: "status", label: "Status" },
    { key: "serials", label: "Active serial IDs" },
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

  const supplierColumns = [
    { key: "name", label: "Supplier" },
    { key: "contact", label: "Contact person" },
    { key: "email", label: "Email" },
    { key: "phone", label: "Phone" },
    { key: "status", label: "Status" },
    ...(isAdmin ? [{ key: "actions", label: "Actions" }] : []),
  ]

  const normalizedSupplierSearch = supplierSearch.trim().toLowerCase()
  const filteredSuppliers = suppliers.filter((supplier) =>
    [
      supplier.name,
      supplier.contact_person,
      supplier.email,
      supplier.phone,
    ].some((value) => value?.toLowerCase().includes(normalizedSupplierSearch))
  )

  const supplierRows = filteredSuppliers.map((supplier) => ({
    id: supplier.id,
    name: supplier.name,
    contact: supplier.contact_person ?? "—",
    email: supplier.email ?? "—",
    phone: supplier.phone ?? "—",
    status: supplier.is_active ? "Active" : "Inactive",
    ...(isAdmin
      ? {
          actions: (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={saving}
                onClick={() => void loadSupplierItems(supplier)}
                className="rounded-md border px-2 py-1 text-xs hover:bg-accent"
              >
                Manage Materials
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={() => openSupplierEdit(supplier)}
                className="rounded-md border px-2 py-1 text-xs hover:bg-accent"
              >
                Edit
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={() => void toggleSupplierStatus(supplier)}
                className="rounded-md border px-2 py-1 text-xs hover:bg-accent"
              >
                {supplier.is_active ? "Deactivate" : "Activate"}
              </button>
            </div>
          ),
        }
      : {}),
  }))

  return (
    <div className="space-y-6">
      <PageHeader
        title="Material Management"
        description="Manage materials, warehouses, stock levels, serial numbers and goods receipts."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <CsvExportButton resource="materials" />
            {isAdmin ? (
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
            ) : undefined}
          </div>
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

          {tab === "allocations" && (
            <div className="space-y-5">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
                <div>
                  <h2 className="text-lg font-semibold">Project Stock Allocations</h2>
                  <p className="text-sm text-muted-foreground">
                    Reserve stock for projects and track partial issue and release.
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <label className="flex flex-col gap-1 text-sm">
                    <span className="font-medium">Project filter</span>
                    <select
                      value={allocationProjectId}
                      onChange={(event) => setAllocationProjectId(event.target.value)}
                      className="min-w-56 rounded-md border bg-background px-3 py-2"
                    >
                      <option value="">All projects</option>
                      {allocationProjects.map((project) => (
                        <option key={project.id} value={project.id}>
                          {project.project_number} — {project.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  {canManageAllocations && (
                    <button
                      type="button"
                      onClick={() => setAllocationFormOpen((open) => !open)}
                      className="self-end rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground"
                    >
                      {allocationFormOpen ? "Cancel" : "New allocation"}
                    </button>
                  )}
                </div>
              </div>

              {allocationError && <ErrorBanner message={allocationError} />}
              {success && <p className="text-sm text-green-700">{success}</p>}

              {canManageAllocations && allocationFormOpen && (
                <form onSubmit={submitProjectAllocation} className="space-y-3 rounded-lg border p-4">
                  <h3 className="font-semibold">Create project allocation</h3>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <label className="flex flex-col gap-1 text-sm">
                      Project
                      <select required value={newAllocationProject}
                        onChange={(event) => setNewAllocationProject(event.target.value)}
                        className="rounded-md border bg-background px-3 py-2">
                        <option value="">Select project</option>
                        {allocationProjects
                          .filter((project) => !["completed", "commissioned"].includes(project.status.toLowerCase()))
                          .map((project) => (
                            <option key={project.id} value={project.id}>
                              {project.project_number} — {project.name}
                            </option>
                          ))}
                      </select>
                    </label>
                    <label className="flex flex-col gap-1 text-sm">
                      Material
                      <select required value={newAllocationMaterial}
                        onChange={(event) => {
                          setNewAllocationMaterial(event.target.value)
                          setNewAllocationSerialIds([])
                        }}
                        className="rounded-md border bg-background px-3 py-2">
                        <option value="">Select material</option>
                        {materials.filter((item) => item.is_active).map((item) => (
                          <option key={item.id} value={item.id}>{item.sku} — {item.name}</option>
                        ))}
                      </select>
                    </label>
                    <label className="flex flex-col gap-1 text-sm">
                      Source warehouse
                      <select required value={newAllocationWarehouse}
                        onChange={(event) => {
                          setNewAllocationWarehouse(event.target.value)
                          setNewAllocationSerialIds([])
                        }}
                        className="rounded-md border bg-background px-3 py-2">
                        <option value="">Select warehouse</option>
                        {warehouses.filter((item) => item.is_active).map((item) => (
                          <option key={item.id} value={item.id}>{item.name}</option>
                        ))}
                      </select>
                    </label>
                    <label className="flex flex-col gap-1 text-sm">
                      Quantity
                      <input required type="number" min="0.001" step="0.001"
                        value={newAllocationQuantity}
                        onChange={(event) => setNewAllocationQuantity(event.target.value)}
                        className="rounded-md border bg-background px-3 py-2" />
                    </label>
                  </div>

                  {materials.find((item) => item.id === newAllocationMaterial)?.is_serialized && (
                    <label className="flex flex-col gap-1 text-sm">
                      Available serial numbers (select one per unit)
                      <select multiple value={newAllocationSerialIds}
                        onChange={(event) => setNewAllocationSerialIds(
                          Array.from(event.target.selectedOptions, (option) => option.value)
                        )}
                        className="min-h-32 rounded-md border bg-background px-3 py-2">
                        {serials.filter((item) =>
                          item.material_id === newAllocationMaterial &&
                          item.warehouse_id === newAllocationWarehouse &&
                          item.status === "In Stock"
                        ).map((item) => (
                          <option key={item.id} value={item.id}>{item.serial_number}</option>
                        ))}
                      </select>
                    </label>
                  )}

                  <button disabled={saving} type="submit"
                    className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50">
                    {saving ? "Saving..." : "Create allocation"}
                  </button>
                </form>
              )}

              {allocationLoading ? (
                <p className="py-8 text-sm text-muted-foreground">Loading project allocations...</p>
              ) : allocationRows.length ? (
                <DataTable columns={allocationColumns} rows={allocationRows} rowKey="id" />
              ) : (
                <EmptyState title="No project allocations"
                  description="Stock allocations will appear here when inventory is reserved for a project." />
              )}

              {canManageAllocations && allocations.some((item) =>
                Number(item.quantity_allocated) - Number(item.quantity_issued) - Number(item.quantity_released) > 0
              ) && (
                <form onSubmit={submitAllocationAction} className="space-y-3 rounded-lg border p-4">
                  <h3 className="font-semibold">Issue or release allocated stock</h3>
                  <div className="grid gap-3 sm:grid-cols-3">
                    <label className="flex flex-col gap-1 text-sm">
                      Allocation
                      <select required value={allocationActionId}
                        onChange={(event) => {
                          setAllocationActionId(event.target.value)
                          setAllocationActionSerialIds([])
                        }}
                        className="rounded-md border bg-background px-3 py-2">
                        <option value="">Select allocation</option>
                        {allocations.filter((item) =>
                          Number(item.quantity_allocated) - Number(item.quantity_issued) - Number(item.quantity_released) > 0
                        ).map((item) => (
                          <option key={item.id} value={item.id}>
                            {materialNameFor(item.material_id)} — remaining {
                              (Number(item.quantity_allocated) - Number(item.quantity_issued) - Number(item.quantity_released)).toFixed(3)
                            }
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="flex flex-col gap-1 text-sm">
                      Action
                      <select value={allocationActionType}
                        onChange={(event) => {
                          setAllocationActionType(event.target.value as "issue" | "release")
                          setAllocationActionSerialIds([])
                        }}
                        className="rounded-md border bg-background px-3 py-2">
                        <option value="issue">Issue to project</option>
                        <option value="release">Release reservation</option>
                      </select>
                    </label>
                    <label className="flex flex-col gap-1 text-sm">
                      Quantity
                      <input required type="number" min="0.001" step="0.001"
                        value={allocationActionQuantity}
                        onChange={(event) => setAllocationActionQuantity(event.target.value)}
                        className="rounded-md border bg-background px-3 py-2" />
                    </label>
                  </div>

                  {(() => {
                    const selected = allocations.find((item) => item.id === allocationActionId)
                    const selectedMaterial = materials.find((item) => item.id === selected?.material_id)
                    if (!selected || !selectedMaterial?.is_serialized) return null
                    const eligibleIds = selected.serial_ids.filter((id) =>
                      serials.some((serial) => serial.id === id && serial.status === "Allocated")
                    )
                    return (
                      <label className="flex flex-col gap-1 text-sm">
                        Allocated serial numbers (select one per unit)
                        <select multiple value={allocationActionSerialIds}
                          onChange={(event) => setAllocationActionSerialIds(
                            Array.from(event.target.selectedOptions, (option) => option.value)
                          )}
                          className="min-h-28 rounded-md border bg-background px-3 py-2">
                          {eligibleIds.map((id) => {
                            const serial = serials.find((item) => item.id === id)
                            return <option key={id} value={id}>{serial?.serial_number ?? id}</option>
                          })}
                        </select>
                      </label>
                    )
                  })()}

                  <button disabled={saving || !allocationActionId} type="submit"
                    className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50">
                    {saving ? "Saving..." : allocationActionType === "issue" ? "Issue stock" : "Release stock"}
                  </button>
                </form>
              )}
            </div>
          )}

          {tab === "suppliers" && (
            <div className="space-y-4">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <h2 className="text-lg font-semibold">Suppliers</h2>
                  <p className="text-sm text-muted-foreground">
                    Manage and view your tenant's suppliers.
                  </p>
                </div>
                <div className="flex flex-col gap-2 sm:flex-row">
                  {isAdmin && (
                    <button
                      type="button"
                      onClick={() => {
                        if (supplierForm) {
                          closeSupplierForm()
                        } else {
                          closeSupplierForm()
                          setSupplierForm(true)
                        }
                      }}
                      className="rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground hover:opacity-90"
                    >
                      {supplierForm ? "Cancel" : "Add supplier"}
                    </button>
                  )}
                  <input
                  type="search"
                  value={supplierSearch}
                  onChange={(event) => setSupplierSearch(event.target.value)}
                  placeholder="Search suppliers..."
                  aria-label="Search suppliers"
                  className="w-full rounded-md border bg-background px-3 py-2 text-sm sm:max-w-xs"
                  />
                </div>
              </div>

              {isAdmin && supplierForm && (
                <form
                  onSubmit={editingSupplierId ? updateSupplier : createSupplier}
                  className="grid gap-3 rounded-lg border p-4 sm:grid-cols-2"
                >
                  <h3 className="font-semibold sm:col-span-2">{editingSupplierId ? "Edit supplier" : "Create supplier"}</h3>

                  <input
                    required
                    maxLength={200}
                    value={supplierName}
                    onChange={(event) => setSupplierName(event.target.value)}
                    placeholder="Supplier name *"
                    aria-label="Supplier name"
                    className="rounded-md border bg-background px-3 py-2 text-sm"
                  />

                  <input
                    maxLength={150}
                    value={supplierContact}
                    onChange={(event) => setSupplierContact(event.target.value)}
                    placeholder="Contact person"
                    aria-label="Contact person"
                    className="rounded-md border bg-background px-3 py-2 text-sm"
                  />

                  <input
                    type="email"
                    maxLength={254}
                    value={supplierEmail}
                    onChange={(event) => setSupplierEmail(event.target.value)}
                    placeholder="Email"
                    aria-label="Supplier email"
                    className="rounded-md border bg-background px-3 py-2 text-sm"
                  />

                  <input
                    type="tel"
                    maxLength={30}
                    value={supplierPhone}
                    onChange={(event) => setSupplierPhone(event.target.value)}
                    placeholder="Phone"
                    aria-label="Supplier phone"
                    className="rounded-md border bg-background px-3 py-2 text-sm"
                  />

                  <textarea
                    value={supplierAddress}
                    onChange={(event) => setSupplierAddress(event.target.value)}
                    placeholder="Address (optional)"
                    aria-label="Supplier address"
                    rows={2}
                    className="rounded-md border bg-background px-3 py-2 text-sm sm:col-span-2"
                  />

                  <div className="flex gap-2 sm:col-span-2">
                    <button
                      type="submit"
                      disabled={saving || !supplierName.trim()}
                      className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50"
                    >
                      {saving ? "Saving..." : editingSupplierId ? "Update supplier" : "Save supplier"}
                    </button>
                    <button
                      type="button"
                      disabled={saving}
                      onClick={closeSupplierForm}
                      className="rounded-md border px-4 py-2 text-sm"
                    >
                      Cancel
                    </button>
                  </div>
                </form>
              )}

              {supplierItemsSupplier && (
                <section className="space-y-4 rounded-lg border p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h3 className="font-semibold">
                        Materials supplied by {supplierItemsSupplier.name}
                      </h3>
                      <p className="text-sm text-muted-foreground">
                        Supplier-specific SKU, pricing, currency and lead time.
                      </p>
                    </div>
                    <div className="flex gap-2">
                      {isAdmin && supplierItemsSupplier.is_active && (
                        <button
                          type="button"
                          onClick={openSupplierItemCreate}
                          disabled={saving}
                          className="rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground"
                        >
                          Add material
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={closeSupplierItems}
                        className="rounded-md border px-3 py-2 text-sm"
                      >
                        Close
                      </button>
                    </div>
                  </div>

                  {supplierItemForm && isAdmin && (
                    <form
                      onSubmit={saveSupplierItem}
                      className="grid gap-3 rounded-md border p-3 sm:grid-cols-2"
                    >
                      <h4 className="font-medium sm:col-span-2">
                        {editingSupplierItemId ? "Edit supplier material" : "Link material"}
                      </h4>

                      {!editingSupplierItemId && (
                        <select
                          required
                          value={supplierItemMaterialId}
                          onChange={(event) => setSupplierItemMaterialId(event.target.value)}
                          className="rounded-md border bg-background px-3 py-2 text-sm sm:col-span-2"
                        >
                          <option value="">Select material *</option>
                          {materials
                            .filter(
                              (material) =>
                                material.is_active &&
                                !supplierItems.some(
                                  (item) => item.material_id === material.id
                                )
                            )
                            .map((material) => (
                              <option key={material.id} value={material.id}>
                                {material.sku} — {material.name}
                              </option>
                            ))}
                        </select>
                      )}

                      {editingSupplierItemId && (
                        <p className="text-sm text-muted-foreground sm:col-span-2">
                          Material: {materials.find((m) => m.id === supplierItemMaterialId)?.name ?? "Unknown"}
                        </p>
                      )}

                      <input
                        value={supplierItemSku}
                        onChange={(event) => setSupplierItemSku(event.target.value)}
                        maxLength={150}
                        placeholder="Supplier SKU (optional)"
                        aria-label="Supplier SKU"
                        className="rounded-md border bg-background px-3 py-2 text-sm"
                      />
                      <input
                        type="number"
                        min="0.01"
                        step="0.01"
                        value={supplierItemCost}
                        onChange={(event) => setSupplierItemCost(event.target.value)}
                        placeholder="Unit cost (optional)"
                        aria-label="Unit cost"
                        className="rounded-md border bg-background px-3 py-2 text-sm"
                      />
                      <input
                        required
                        minLength={3}
                        maxLength={3}
                        value={supplierItemCurrency}
                        onChange={(event) => setSupplierItemCurrency(event.target.value.toUpperCase())}
                        placeholder="Currency (e.g. INR)"
                        aria-label="Currency"
                        className="rounded-md border bg-background px-3 py-2 text-sm"
                      />
                      <input
                        type="number"
                        min="0"
                        step="1"
                        value={supplierItemLeadTime}
                        onChange={(event) => setSupplierItemLeadTime(event.target.value)}
                        placeholder="Lead time in days (optional)"
                        aria-label="Lead time in days"
                        className="rounded-md border bg-background px-3 py-2 text-sm"
                      />

                      <div className="flex gap-2 sm:col-span-2">
                        <button
                          type="submit"
                          disabled={saving || (!editingSupplierItemId && !supplierItemMaterialId)}
                          className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50"
                        >
                          {saving ? "Saving..." : editingSupplierItemId ? "Update association" : "Link material"}
                        </button>
                        <button
                          type="button"
                          disabled={saving}
                          onClick={() => {
                            setSupplierItemForm(false)
                            setEditingSupplierItemId(null)
                          }}
                          className="rounded-md border px-4 py-2 text-sm"
                        >
                          Cancel
                        </button>
                      </div>
                    </form>
                  )}

                  {supplierItemsError && (
                    <p className="rounded-md border border-destructive/40 p-3 text-sm text-destructive">
                      {supplierItemsError}
                    </p>
                  )}

                  {supplierItemsLoading ? (
                    <p className="py-4 text-sm text-muted-foreground">Loading supplier materials...</p>
                  ) : supplierItems.length ? (
                    <DataTable
                      columns={[
                        { key: "material", label: "Material" },
                        { key: "sku", label: "Supplier SKU" },
                        { key: "cost", label: "Unit cost" },
                        { key: "currency", label: "Currency" },
                        { key: "lead", label: "Lead time (days)" },
                        ...(isAdmin ? [{ key: "actions", label: "Actions" }] : []),
                      ]}
                      rows={supplierItems.map((item) => ({
                        id: item.id,
                        material: (() => {
                          const material = materials.find((m) => m.id === item.material_id)
                          return material ? `${material.sku} — ${material.name}` : "Unknown material"
                        })(),
                        sku: item.supplier_sku ?? "—",
                        cost: item.unit_cost ?? "—",
                        currency: item.currency ?? "—",
                        lead: item.lead_time_days ?? "—",
                        ...(isAdmin
                          ? {
                              actions: (
                                <button
                                  type="button"
                                  disabled={saving}
                                  onClick={() => openSupplierItemEdit(item)}
                                  className="rounded-md border px-2 py-1 text-xs hover:bg-accent"
                                >
                                  Edit
                                </button>
                              ),
                            }
                          : {}),
                      }))}
                      rowKey="id"
                    />
                  ) : (
                    <EmptyState
                      title="No materials linked"
                      description="Link an existing active inventory material to this supplier."
                    />
                  )}
                </section>
              )}

              {supplierLoading ? (
                <p className="py-8 text-sm text-muted-foreground">Loading suppliers...</p>
              ) : supplierError ? (
                <div className="rounded-md border border-destructive/40 p-4">
                  <p className="text-sm text-destructive">{supplierError}</p>
                  <button
                    type="button"
                    onClick={() => setTab("overview")}
                    className="mt-2 text-sm underline"
                  >
                    Return to inventory
                  </button>
                </div>
              ) : supplierRows.length ? (
                <DataTable columns={supplierColumns} rows={supplierRows} rowKey="id" />
              ) : (
                <EmptyState
                  title={supplierSearch ? "No matching suppliers" : "No suppliers yet"}
                  description={
                    supplierSearch
                      ? "Try another supplier name, contact, email or phone."
                      : "Suppliers will appear here after they are added."
                  }
                />
              )}
            </div>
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
