import { useCallback, useEffect, useState } from "react"
import { isAxiosError } from "axios"
import { useNavigate, useParams } from "react-router-dom"
import { useAuth } from "@/contexts/useAuth"

import { api } from "@/lib/api"
import { PageHeader } from "@/components/shared/PageHeader"
import { ErrorBanner } from "@/components/shared/ErrorBanner"
import { StatusBadge } from "@/components/shared/StatusBadge"

interface Survey {
  id: string
  assigned_engineer_id: string
  customer_name: string
  site_address: string
  status: string
  scheduled_at: string | null
  roof_type: string | null
  usable_area: number | null
  dimensions: string | null
  orientation: string | null
  obstructions: string | null
  shading_observations: string | null
  electrical_infrastructure: string | null
  gps_latitude: number | null
  gps_longitude: number | null
  gps_accuracy_meters: number | null
  gps_captured_at: string | null
  notes: string | null
}

interface SurveyForm {
  roof_type: string
  usable_area: string
  dimensions: string
  orientation: string
  obstructions: string
  shading_observations: string
  electrical_infrastructure: string
  gps_latitude: number | null
  gps_longitude: number | null
  gps_accuracy_meters: number | null
  gps_captured_at: string | null
  notes: string
}

interface SurveyPhoto {
  id: string
  file_name: string
  content_type: string
  file_size_bytes: number | null
}

interface Survey {
  // retain all existing fields
  photos: SurveyPhoto[]
}

function getErrorMessage(error: unknown): string {
  if (isAxiosError(error)) {
    return error.response?.data?.detail ?? error.message
  }
  return "An unexpected error occurred."
}

function getStatusVariant(
  status: string,
): "success" | "warning" | "error" | "neutral" {
  if (status === "Approved") return "success"
  if (status === "Returned for Clarification") return "error"
  if (status === "Draft" || status === "Submitted") return "warning"
  return "neutral"
}

function toForm(survey: Survey): SurveyForm {
  return {
    roof_type: survey.roof_type ?? "",
    usable_area: survey.usable_area?.toString() ?? "",
    dimensions: survey.dimensions ?? "",
    orientation: survey.orientation ?? "",
    obstructions: survey.obstructions ?? "",
    shading_observations: survey.shading_observations ?? "",
    electrical_infrastructure: survey.electrical_infrastructure ?? "",
    gps_latitude: survey.gps_latitude,
    gps_longitude: survey.gps_longitude,
    gps_accuracy_meters: survey.gps_accuracy_meters,
    gps_captured_at: survey.gps_captured_at,
    notes: survey.notes ?? "",
  }
}

export default function SurveyDetailPage() {
  const { surveyId } = useParams<{ surveyId: string }>()
  const navigate = useNavigate()
  const { user } = useAuth()

  const [survey, setSurvey] = useState<Survey | null>(null)
  const [form, setForm] = useState<SurveyForm | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [capturingGps, setCapturingGps] = useState(false)
  const [error, setError] = useState("")
  const [message, setMessage] = useState("")
  const [uploading, setUploading] = useState(false)
  const [reviewComments, setReviewComments] = useState("")
  const loadSurvey = useCallback(async () => {
    if (!surveyId) return

    try {
      setError("")
      const response = await api.get<Survey>(`/api/v1/surveys/${surveyId}`)
      setSurvey(response.data)
      setForm(toForm(response.data))
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }, [surveyId])

  useEffect(() => {
    void loadSurvey()
  }, [loadSurvey])

  const isAssignedEngineer =
    user?.role === "survey_engineer" &&
    survey?.assigned_engineer_id === user.db_user_id

  const canReview =
    user !== null &&
    ["tenant_admin", "project_manager"].includes(user.role)

  const editable =
    isAssignedEngineer &&
    survey !== null &&
    ["Scheduled", "Draft", "Returned for Clarification"].includes(
      survey.status,
    )

  const reviewable = canReview && survey?.status === "Submitted"

  async function returnForClarification() {
    if (!surveyId || !reviewComments.trim()) {
      setError("Comments are required when returning a survey.")
      return
    }

    setSaving(true)
    setError("")
    setMessage("")

    try {
      const response = await api.post<Survey>(
        `/api/v1/surveys/${surveyId}/return`,
        { comments: reviewComments.trim() },
      )
      setSurvey(response.data)
      setForm(toForm(response.data))
      setReviewComments("")
      setMessage("Survey returned for clarification.")
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  async function approveSurvey() {
    if (!surveyId) return

    setSaving(true)
    setError("")
    setMessage("")

    try {
      const response = await api.post<Survey>(
        `/api/v1/surveys/${surveyId}/approve`,
      )
      setSurvey(response.data)
      setForm(toForm(response.data))
      setMessage("Survey approved successfully.")
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  function updateField<K extends keyof SurveyForm>(
    field: K,
    value: SurveyForm[K],
  ) {
    setForm((current) =>
      current ? { ...current, [field]: value } : current,
    )
  }

  function captureGps() {
    if (!navigator.geolocation) {
      setError("GPS capture is not supported by this browser.")
      return
    }

    setCapturingGps(true)
    setError("")
    setMessage("")

    navigator.geolocation.getCurrentPosition(
      (position) => {
        setForm((current) =>
          current
            ? {
              ...current,
              gps_latitude: position.coords.latitude,
              gps_longitude: position.coords.longitude,
              gps_accuracy_meters: position.coords.accuracy,
              gps_captured_at: new Date(
                position.timestamp,
              ).toISOString(),
            }
            : current,
        )
        setCapturingGps(false)
        setMessage("GPS coordinates captured.")
      },
      (gpsError) => {
        setCapturingGps(false)
        setError(`GPS capture failed: ${gpsError.message}`)
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
    )
  }

  async function saveDraft(): Promise<boolean> {
    if (!surveyId || !form) return false

    if (
      (form.gps_latitude === null) !==
      (form.gps_longitude === null)
    ) {
      setError("GPS latitude and longitude must be provided together.")
      return false
    }

    setSaving(true)
    setError("")
    setMessage("")

    try {
      const payload = {
        ...form,
        usable_area: form.usable_area === "" ? null : form.usable_area,
      }

      const response = await api.patch<Survey>(
        `/api/v1/surveys/${surveyId}`,
        payload,
      )
      setSurvey(response.data)
      setForm(toForm(response.data))
      setMessage("Survey draft saved.")
      return true
    } catch (err) {
      setError(getErrorMessage(err))
      return false
    } finally {
      setSaving(false)
    }
  }
  async function uploadPhotos(files: FileList | null) {
    if (!surveyId || !files || files.length === 0) return

    const allowedTypes = ["image/jpeg", "image/png", "image/webp"]
    const selectedFiles = Array.from(files)

    if (selectedFiles.some((file) => !allowedTypes.includes(file.type))) {
      setError("Only JPEG, PNG and WebP photos are supported.")
      return
    }

    setUploading(true)
    setError("")
    setMessage("")

    try {
      for (const file of selectedFiles) {
        const urlResponse = await api.post<{
          upload_url: string
          s3_key: string
          expires_in: number
        }>(`/api/v1/surveys/${surveyId}/photos/upload-url`, {
          file_name: file.name,
          content_type: file.type,
          file_size_bytes: file.size,
        })

        const uploadResponse = await fetch(urlResponse.data.upload_url, {
          method: "PUT",
          headers: {
            "Content-Type": file.type,
          },
          body: file,
        })

        if (!uploadResponse.ok) {
          throw new Error(`S3 upload failed for ${file.name}.`)
        }

        await api.post(`/api/v1/surveys/${surveyId}/photos`, {
          s3_key: urlResponse.data.s3_key,
          file_name: file.name,
          content_type: file.type,
          file_size_bytes: file.size,
        })
      }

      await loadSurvey()
      setMessage("Site photos uploaded successfully.")
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setUploading(false)
    }
  }
  async function submitForReview() {
    if (!surveyId) return

    const saved = await saveDraft()
    if (!saved) return

    setSaving(true)
    setError("")
    setMessage("")

    try {
      const response = await api.post<Survey>(
        `/api/v1/surveys/${surveyId}/submit`,
      )
      setSurvey(response.data)
      setForm(toForm(response.data))
      setMessage("Survey submitted for review.")
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return <p className="text-sm text-muted-foreground">Loading survey...</p>
  }

  if (!survey || !form) {
    return (
      <div className="space-y-4">
        <button
          type="button"
          onClick={() => navigate("/app/surveys")}
          className="text-sm underline"
        >
          Back to surveys
        </button>
        {error && <ErrorBanner message={error} />}
      </div>
    )
  }

  const inputClass =
    "w-full rounded-md border bg-background px-3 py-2 text-sm disabled:cursor-not-allowed disabled:opacity-60"

  return (
    <div className="space-y-6 pb-24">
      <PageHeader
        title="Site Survey"
        description={`${survey.customer_name} — ${survey.site_address}`}
        actions={
          <StatusBadge
            status={getStatusVariant(survey.status)}
            label={survey.status}
          />
        }
      />

      <button
        type="button"
        onClick={() => navigate("/app/surveys")}
        className="text-sm text-muted-foreground underline"
      >
        Back to surveys
      </button>

      {error && <ErrorBanner message={error} />}
      {message && (
        <p role="status" className="rounded-md bg-muted p-3 text-sm">
          {message}
        </p>
      )}

      <section className="rounded-lg border bg-card p-4">
        <h2 className="mb-3 font-semibold">Survey Information</h2>
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-muted-foreground">Customer</dt>
            <dd className="font-medium">{survey.customer_name}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Site</dt>
            <dd className="font-medium">{survey.site_address}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Scheduled</dt>
            <dd>
              {survey.scheduled_at
                ? new Date(survey.scheduled_at).toLocaleString()
                : "Not scheduled"}
            </dd>
          </div>
        </dl>
      </section>

      <section className="space-y-4 rounded-lg border bg-card p-4">
        <h2 className="font-semibold">Roof Details</h2>

        <label className="block space-y-1 text-sm">
          <span className="font-medium">Roof Type</span>
          <select
            className={inputClass}
            disabled={!editable}
            value={form.roof_type}
            onChange={(event) => updateField("roof_type", event.target.value)}
          >
            <option value="">Select roof type</option>
            <option value="Flat">Flat</option>
            <option value="Sloped">Sloped</option>
            <option value="Metal Sheet">Metal Sheet</option>
            <option value="Other">Other</option>
          </select>
        </label>

        <label className="block space-y-1 text-sm">
          <span className="font-medium">Usable Roof Area (sq. m)</span>
          <input
            type="number"
            min="0"
            step="0.01"
            className={inputClass}
            disabled={!editable}
            value={form.usable_area}
            onChange={(event) =>
              updateField("usable_area", event.target.value)
            }
          />
        </label>

        <label className="block space-y-1 text-sm">
          <span className="font-medium">Dimensions</span>
          <input
            className={inputClass}
            disabled={!editable}
            value={form.dimensions}
            onChange={(event) => updateField("dimensions", event.target.value)}
            placeholder="Enter measured dimensions"
          />
        </label>

        <label className="block space-y-1 text-sm">
          <span className="font-medium">Orientation</span>
          <input
            className={inputClass}
            disabled={!editable}
            value={form.orientation}
            onChange={(event) => updateField("orientation", event.target.value)}
            placeholder="e.g. South-facing"
          />
        </label>
      </section>

      <section className="space-y-4 rounded-lg border bg-card p-4">
        <h2 className="font-semibold">Site Conditions</h2>

        <label className="block space-y-1 text-sm">
          <span className="font-medium">Obstructions</span>
          <textarea
            rows={3}
            className={inputClass}
            disabled={!editable}
            value={form.obstructions}
            onChange={(event) => updateField("obstructions", event.target.value)}
          />
        </label>

        <label className="block space-y-1 text-sm">
          <span className="font-medium">Shading Observations</span>
          <textarea
            rows={3}
            className={inputClass}
            disabled={!editable}
            value={form.shading_observations}
            onChange={(event) =>
              updateField("shading_observations", event.target.value)
            }
          />
        </label>
      </section>

      <section className="space-y-4 rounded-lg border bg-card p-4">
        <h2 className="font-semibold">Electrical Infrastructure</h2>
        <textarea
          rows={4}
          className={inputClass}
          disabled={!editable}
          value={form.electrical_infrastructure}
          onChange={(event) =>
            updateField("electrical_infrastructure", event.target.value)
          }
          placeholder="Record electrical infrastructure observations"
        />
      </section>

      <section className="space-y-4 rounded-lg border bg-card p-4">
        <div>
          <h2 className="font-semibold">GPS Location</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Capture the current site coordinates using the device location.
            GPS does not measure roof dimensions or shading.
          </p>
        </div>

        {editable && (
          <button
            type="button"
            onClick={captureGps}
            disabled={capturingGps}
            className="rounded-md border px-4 py-2 text-sm font-medium disabled:opacity-50"
          >
            {capturingGps ? "Capturing GPS..." : "Capture GPS Location"}
          </button>
        )}

        {form.gps_latitude !== null && form.gps_longitude !== null ? (
          <>
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-muted-foreground">Latitude</dt>
              <dd>{form.gps_latitude.toFixed(7)}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Longitude</dt>
              <dd>{form.gps_longitude.toFixed(7)}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Accuracy</dt>
              <dd>
                {form.gps_accuracy_meters !== null
                  ? `${form.gps_accuracy_meters.toFixed(1)} metres`
                  : "Not available"}
              </dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Captured</dt>
              <dd>
                {form.gps_captured_at
                  ? new Date(form.gps_captured_at).toLocaleString()
                  : "Not available"}
              </dd>
            </div>
          </dl>
          <iframe
            title="Survey GPS site location"
            src={`https://www.google.com/maps?q=${form.gps_latitude},${form.gps_longitude}&z=16&output=embed`}
            className="h-72 w-full rounded-md border"
            loading="lazy"
            referrerPolicy="no-referrer-when-downgrade"
          />
          </>
        ) : (
          <p className="text-sm text-muted-foreground">
            GPS coordinates have not been captured.
          </p>
        )}
      </section>
      <section className="space-y-4 rounded-lg border bg-card p-4">
        <div>
          <h2 className="font-semibold">Site Photos</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Capture roof, obstructions and electrical infrastructure photos.
          </p>
        </div>

        {editable && (
          <label className="inline-flex cursor-pointer items-center rounded-md border px-4 py-2 text-sm font-medium">
            {uploading ? "Uploading photos..." : "Capture or Select Photos"}
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              capture="environment"
              multiple
              disabled={uploading}
              className="sr-only"
              onChange={(event) => {
                void uploadPhotos(event.target.files)
                event.target.value = ""
              }}
            />
          </label>
        )}

        {survey.photos?.length ? (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {survey.photos.map((photo) => (
              <PhotoThumbnail
                key={photo.id}
                surveyId={survey.id}
                photo={photo}
              />
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            No site photos uploaded yet.
          </p>
        )}
      </section>
      <section className="space-y-2 rounded-lg border bg-card p-4">
        <h2 className="font-semibold">Additional Notes</h2>
        <textarea
          rows={4}
          className={inputClass}
          disabled={!editable}
          value={form.notes}
          onChange={(event) => updateField("notes", event.target.value)}
        />
      </section>

      {reviewable && (
        <section className="space-y-4 rounded-lg border bg-card p-4">
          <div>
            <h2 className="font-semibold">Survey Review</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Review the submitted site information and photos before making a decision.
            </p>
          </div>

          <label className="block space-y-1 text-sm">
            <span className="font-medium">Clarification comments</span>
            <textarea
              rows={4}
              className="w-full rounded-md border bg-background p-3"
              value={reviewComments}
              onChange={(event) => setReviewComments(event.target.value)}
              placeholder="Explain what needs clarification before returning the survey."
            />
          </label>

          <div className="flex flex-col gap-3 sm:flex-row">
            <button
              type="button"
              disabled={saving || !reviewComments.trim()}
              onClick={() => void returnForClarification()}
              className="flex-1 rounded-md border px-4 py-3 text-sm font-semibold disabled:opacity-50"
            >
              Return for Clarification
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={() => void approveSurvey()}
              className="flex-1 rounded-md bg-primary px-4 py-3 text-sm font-semibold text-primary-foreground disabled:opacity-50"
            >
              {saving ? "Processing..." : "Approve Survey"}
            </button>
          </div>
        </section>
      )}

      {editable && (
        <div className="fixed inset-x-0 bottom-0 z-20 border-t bg-background/95 p-3 shadow-lg backdrop-blur">
          <div className="mx-auto flex max-w-5xl gap-3">
            <button
              type="button"
              disabled={saving}
              onClick={() => void saveDraft()}
              className="flex-1 rounded-md border px-4 py-3 text-sm font-semibold disabled:opacity-50"
            >
              Save Draft
            </button>
            <button
              type="button"
              disabled={saving}
              onClick={() => void submitForReview()}
              className="flex-1 rounded-md bg-primary px-4 py-3 text-sm font-semibold text-primary-foreground disabled:opacity-50"
            >
              {saving ? "Processing..." : "Submit for Review"}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}


function PhotoThumbnail({
  surveyId,
  photo,
}: {
  surveyId: string
  photo: SurveyPhoto
}) {
  const [url, setUrl] = useState("")
  const [error, setError] = useState("")
  const [lightboxOpen, setLightboxOpen] = useState(false)

  useEffect(() => {
    if (!lightboxOpen) return

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setLightboxOpen(false)
    }

    window.addEventListener("keydown", handleKeyDown)
    return () => window.removeEventListener("keydown", handleKeyDown)
  }, [lightboxOpen])

  useEffect(() => {
    let active = true

    api
      .get<{ view_url: string }>(
        `/api/v1/surveys/${surveyId}/photos/${photo.id}/view-url`,
      )
      .then((response) => {
        if (active) setUrl(response.data.view_url)
      })
      .catch(() => {
        if (active) setError("Photo unavailable")
      })

    return () => {
      active = false
    }
  }, [surveyId, photo.id])

  return (
    <div className="overflow-hidden rounded-md border">
      {url ? (
        <button
          type="button"
          onClick={() => setLightboxOpen(true)}
          aria-label={`View ${photo.file_name}`}
          className="block w-full cursor-zoom-in"
        >
          <img
            src={url}
            alt={photo.file_name}
            className="h-36 w-full object-cover"
          />
        </button>
      ) : (
        <div className="flex h-36 items-center justify-center text-sm text-muted-foreground">
          {error || "Loading photo..."}
        </div>
      )}
      <p className="truncate px-2 py-2 text-xs">{photo.file_name}</p>

      {lightboxOpen && url && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`Photo: ${photo.file_name}`}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/90 p-4"
          onClick={() => setLightboxOpen(false)}
        >
          <button
            type="button"
            aria-label="Close photo"
            onClick={() => setLightboxOpen(false)}
            className="absolute right-4 top-4 rounded-md bg-white px-4 py-2 text-sm font-semibold text-black"
          >
            Close
          </button>
          <img
            src={url}
            alt={photo.file_name}
            className="max-h-[85vh] max-w-full rounded-md object-contain"
            onClick={(event) => event.stopPropagation()}
          />
        </div>
      )}
    </div>
  )
}
