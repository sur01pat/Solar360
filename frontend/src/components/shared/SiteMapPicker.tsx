import { useEffect, useRef, useState } from "react"
import { importLibrary, setOptions } from "@googlemaps/js-api-loader"

interface SiteMapPickerProps {
  latitude: number | null
  longitude: number | null
  onChange: (latitude: number, longitude: number) => void
}

let mapsConfigured = false

export function SiteMapPicker({
  latitude,
  longitude,
  onChange,
}: SiteMapPickerProps) {
  const mapElement = useRef<HTMLDivElement>(null)
  const initialLatitude = useRef(latitude)
  const initialLongitude = useRef(longitude)
  const mapRef = useRef<google.maps.Map | null>(null)
  const markerRef = useRef<google.maps.Marker | null>(null)
  const onChangeRef = useRef(onChange)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    onChangeRef.current = onChange
  }, [onChange])

  useEffect(() => {
    let cancelled = false

    async function initializeMap() {
      const key = import.meta.env.VITE_GOOGLE_MAPS_API_KEY

      if (!key) {
        setError("Google Maps API key is not configured.")
        return
      }

      try {
        if (!mapsConfigured) {
          setOptions({ key, v: "weekly" })
          mapsConfigured = true
        }

        const { Map } = await importLibrary("maps") as google.maps.MapsLibrary

        if (cancelled || !mapElement.current) return

        const hasInitialCoordinates =
          initialLatitude.current !== null &&
          initialLongitude.current !== null

        const initialPosition = hasInitialCoordinates
          ? {
              lat: initialLatitude.current!,
              lng: initialLongitude.current!,
            }
          : { lat: 20.5937, lng: 78.9629 }

        const map = new Map(mapElement.current, {
          center: initialPosition,
          zoom: hasInitialCoordinates ? 15 : 5,
          mapTypeControl: true,
          streetViewControl: false,
          fullscreenControl: true,
        })

        mapRef.current = map

        if (hasInitialCoordinates) {
          markerRef.current = new google.maps.Marker({
            position: initialPosition,
            map,
          })
        }

        map.addListener("click", (event: google.maps.MapMouseEvent) => {
          if (!event.latLng) return

          const selectedLatitude = event.latLng.lat()
          const selectedLongitude = event.latLng.lng()

          markerRef.current?.setMap(null)
          markerRef.current = new google.maps.Marker({
            position: event.latLng,
            map,
          })

          onChangeRef.current(selectedLatitude, selectedLongitude)
        })
      } catch {
        if (!cancelled) {
          setError("Unable to load Google Maps. Check the API key and enabled APIs.")
        }
      }
    }

    void initializeMap()

    return () => {
      cancelled = true
      markerRef.current?.setMap(null)
      mapRef.current = null
    }
  }, [])

  useEffect(() => {
    if (!mapRef.current || latitude === null || longitude === null) return

    const position = { lat: latitude, lng: longitude }
    markerRef.current?.setMap(null)
    markerRef.current = new google.maps.Marker({
      position,
      map: mapRef.current,
    })
    mapRef.current.setCenter(position)
    mapRef.current.setZoom(15)
  }, [latitude, longitude])

  if (error) {
    return (
      <div role="alert" className="rounded-md border border-destructive p-3 text-sm text-destructive">
        {error}
      </div>
    )
  }

  return (
    <div className="space-y-2">
      <div
        ref={mapElement}
        aria-label="Select site location on Google Maps"
        className="h-72 w-full rounded-md border bg-muted"
      />
      <p className="text-xs text-muted-foreground">
        Click the map to place or move the site location pin.
      </p>
      {latitude !== null && longitude !== null && (
        <p className="text-xs text-muted-foreground">
          Coordinates: {latitude.toFixed(6)}, {longitude.toFixed(6)}
        </p>
      )}
    </div>
  )
}
