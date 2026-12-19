"use client"

import React, { useCallback, useEffect, useRef, useState } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import {
  Camera,
  MapPin,
  CheckCircle2,
  XCircle,
  Loader2,
  History,
  ScanFace,
} from "lucide-react"
import { api } from "@/lib/api"
import { useAuth } from "@/contexts/auth-context"

interface AttendanceRecord {
  id: number
  attendance_date: string
  check_in_time: string | null
  check_out_time: string | null
  attendance_status: string
  total_work_minutes: number
  verification_method: string
}

type Verdict = "idle" | "scanning" | "face_ok" | "face_fail" | "error"

function dataUrlToBlob(dataUrl: string): Blob {
  const [head, b64] = dataUrl.split(",")
  const mime = head.match(/data:([^;]+)/)?.[1] || "image/jpeg"
  const bin = atob(b64)
  const arr = new Uint8Array(bin.length)
  for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i)
  return new Blob([arr], { type: mime })
}

// Map a backend reason (or error detail) to a specific, actionable message.
// Only displayed when supported by the actual detection result.
const REASON_MESSAGES: Record<string, string> = {
  no_face: "No face detected. Ensure your face is clearly in view of the camera.",
  face_too_small: "Face too far from camera. Move closer so your face is clearly visible.",
  poor_lighting: "Poor lighting. Please use a well-lit area.",
  blurry: "Image too blurry. Stabilize the camera and remove glare, then retry.",
  multiple_faces: "Multiple faces detected. Only one person should be in frame.",
  poor_quality: "Poor image quality. Please retry with a clearer frame.",
  no_match: "Face does not match the registered employee.",
}

function extractReason(detail: any): string | null {
  if (!detail) return null
  if (typeof detail === "string") {
    // Best-effort: the backend message often embeds the reason key.
    for (const key of Object.keys(REASON_MESSAGES)) {
      if (detail.toLowerCase().includes(key.replace(/_/g, " "))) return key
    }
    return null
  }
  if (Array.isArray(detail)) {
    const first = detail[0]
    if (first && typeof first.msg === "string") return null
  }
  if (typeof detail === "object" && typeof detail.reason === "string") return detail.reason
  return null
}

export default function AttendancePage() {
  const { user } = useAuth()
  const videoRef = useRef<HTMLVideoElement>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const [cameraError, setCameraError] = useState<string | null>(null)
  const [gpsError, setGpsError] = useState<string | null>(null)
  const [gps, setGps] = useState<{ latitude: number; longitude: number; accuracy: number } | null>(null)
  const [faceImage, setFaceImage] = useState<string | null>(null)
  const [faceRegistered, setFaceRegistered] = useState(false)
  const [cameraActive, setCameraActive] = useState(false)
  const [videoReady, setVideoReady] = useState(false)
  const [cameraInfo, setCameraInfo] = useState<{
    status: string
    requestedWidth: number
    requestedHeight: number
    actualWidth: number
    actualHeight: number
    videoWidth: number
    videoHeight: number
    capturedWidth: number
    capturedHeight: number
    atRequested: boolean
    deviceLabel: string
  } | null>(null)
  const [verdict, setVerdict] = useState<Verdict>("idle")
  const [message, setMessage] = useState<string | null>(null)
  const [working, setWorking] = useState(false)
  const [today, setToday] = useState<AttendanceRecord | null>(null)
  const [history, setHistory] = useState<AttendanceRecord[]>([])

  const startCamera = useCallback(async () => {
    setCameraError(null)
    setVideoReady(false)
    setCameraActive(false)
    setCameraInfo(null)
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        setCameraError("Camera is not available in this browser.")
        return
      }
      // Request 1280x720 when supported; browsers fall back gracefully if not.
      // Using "ideal" (not "exact") avoids UnsupportedState errors on webcams
      // that cannot hit the exact resolution.
      const constraints = {
        video: {
          facingMode: "user",
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      }
      const stream = await navigator.mediaDevices.getUserMedia(constraints)
      const video = videoRef.current
      if (!video) {
        setCameraError("Video element not found.")
        return
      }
      video.srcObject = stream
      streamRef.current = stream

      await new Promise<void>((resolve, reject) => {
        const onLoaded = () => {
          video.removeEventListener("loadedmetadata", onLoaded)
          video.removeEventListener("error", onVideoError)
          resolve()
        }
        const onVideoError = (err: any) => {
          video.removeEventListener("loadedmetadata", onLoaded)
          video.removeEventListener("error", onVideoError)
          reject(err)
        }
        video.addEventListener("loadedmetadata", onLoaded, { once: true })
        video.addEventListener("error", onVideoError, { once: true })
        if (video.readyState >= 2) {
          onLoaded()
        }
        void video.play().catch(reject)
      })

      setCameraActive(true)
      setVideoReady(true)

      // Capture actual camera + video dimensions for the diagnostics panel.
      const tracks = stream.getVideoTracks()
      const settings = tracks[0]?.getSettings?.() || {}
      setCameraInfo({
        status: "active",
        requestedWidth: 1280,
        requestedHeight: 720,
        actualWidth: settings.width || video.videoWidth,
        actualHeight: settings.height || video.videoHeight,
        videoWidth: video.videoWidth,
        videoHeight: video.videoHeight,
        capturedWidth: 0,
        capturedHeight: 0,
        atRequested: Math.abs((settings.width || video.videoWidth) - 1280) <= 1 &&
          Math.abs((settings.height || video.videoHeight) - 720) <= 1,
        deviceLabel: tracks[0]?.label || "Camera",
      })
    } catch (err: any) {
      setCameraError(err?.message || "Unable to access camera.")
      setCameraActive(false)
      setVideoReady(false)
    }
  }, [])

  const stopCamera = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
    if (videoRef.current) {
      videoRef.current.srcObject = null
    }
    setCameraActive(false)
    setVideoReady(false)
    setVerdict("idle")
    setMessage(null)
  }, [])

  const captureFace = useCallback(async (): Promise<string | null> => {
    const video = videoRef.current
    if (!video || !video.videoWidth || !video.videoHeight) {
      console.warn("[capture] video not ready", {
        hasVideo: !!video,
        videoWidth: video?.videoWidth,
        videoHeight: video?.videoHeight,
        readyState: video?.readyState,
      })
      return null
    }
    // Canvas matches the video stream exactly (no resizing).
    const canvas = document.createElement("canvas")
    canvas.width = video.videoWidth
    canvas.height = video.videoHeight
    const ctx = canvas.getContext("2d", { willReadFrequently: true })
    if (!ctx) return null
    ctx.drawImage(video, 0, 0)

    // Diagnostic: verify the captured frame is not blank/black.
    const sample = ctx.getImageData(0, 0, canvas.width, canvas.height).data
    let sum = 0, max = 0, n = 0
    for (let i = 0; i < sample.length; i += 4 * 97) {
      const lum = sample[i] + sample[i + 1] + sample[i + 2]
      sum += lum
      if (lum > max) max = lum
      n++
    }
    const avg = n ? sum / (n * 3) : 0
    console.info("[capture] frame", {
      width: canvas.width,
      height: canvas.height,
      avgLuma: Math.round(avg),
      maxLuma: max,
    })

    // Preserve resolution; minimal compression (0.95).
    const dataUrl = canvas.toDataURL("image/jpeg", 0.95)
    console.info("[capture] dataUrlLength", dataUrl.length)

    // Reflect captured dimensions in the diagnostics panel.
    setCameraInfo((prev) => prev
      ? { ...prev, capturedWidth: canvas.width, capturedHeight: canvas.height }
      : {
          status: "active",
          requestedWidth: 1280, requestedHeight: 720,
          actualWidth: video.videoWidth, actualHeight: video.videoHeight,
          videoWidth: video.videoWidth, videoHeight: video.videoHeight,
          capturedWidth: canvas.width, capturedHeight: canvas.height,
          atRequested: video.videoWidth === 1280 && video.videoHeight === 720,
          deviceLabel: "Camera",
        })
    return dataUrl
  }, [])

  const verifyFace = useCallback(async (dataUrl: string) => {
    const fd = new FormData()
    fd.append("image", dataUrlToBlob(dataUrl), "face.jpg")
    // Use the shared axios client so the access token/cookie is attached and
    // a 401 triggers the refresh-token interceptor (single safe retry).
    // Do NOT read the HttpOnly access_token from document.cookie here.
    return api.post(`/face/verify-me`, fd, {
      headers: { "Content-Type": "multipart/form-data" },
    })
  }, [])

  const requestGps = useCallback(() => {
    setGpsError(null)
    if (!navigator.geolocation) {
      setGpsError("Geolocation is not supported by this browser.")
      return
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => setGps({ latitude: pos.coords.latitude, longitude: pos.coords.longitude, accuracy: pos.coords.accuracy }),
      (err) => setGpsError(err?.message || "Location permission denied."),
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
    )
  }, [])

  const loadTodayAndHistory = useCallback(async () => {
    try {
      const res = await api.get("/attendance/my-attendance")
      const records: AttendanceRecord[] = res.data || []
      setHistory(records.slice(0, 30))
      const todayStr = new Date().toISOString().slice(0, 10)
      setToday(records.find((r) => r.attendance_date === todayStr) || null)
    } catch (err) {
      console.error("Failed to load attendance", err)
    }
  }, [])

  useEffect(() => {
    loadTodayAndHistory()
  }, [loadTodayAndHistory])

  const handleCapture = async () => {
    setWorking(true)
    setMessage(null)
    setVerdict("scanning")
    try {
      const d = await captureFace()
      if (!d) {
        setVerdict("error")
        setMessage("No camera frame available. Start the camera first.")
        return
      }
      setFaceImage(d)
      setVerdict("face_ok")
      setMessage("Face captured. Click Verify to confirm, or Check in / Check out.")
    } finally {
      setWorking(false)
    }
  }

  const handleVerify = async () => {
    if (!faceImage) return
    setWorking(true)
    setMessage(null)
    setVerdict("scanning")
    try {
      const res = await verifyFace(faceImage)
      const data = res.data
      if (data?.verified) {
        setFaceRegistered(true)
        setVerdict("face_ok")
        setMessage("Face verified successfully.")
      } else {
        const reason = data?.reason || extractReason(data)
        setVerdict("face_fail")
        setMessage((reason && REASON_MESSAGES[reason]) || data?.message || "Face verification failed.")
      }
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      if (typeof detail === "object" && detail) {
        // FastAPI validation error array or structured detail
        const reason = extractReason(detail)
        setVerdict("face_fail")
        setMessage((reason && REASON_MESSAGES[reason]) || "Face verification failed.")
      } else {
        const reason = extractReason(detail)
        setVerdict("face_fail")
        setMessage((reason && REASON_MESSAGES[reason]) || (typeof detail === "string" ? detail : "Face verification failed."))
      }
    } finally {
      setWorking(false)
    }
  }

  const handleCheckIn = async () => {
    if (!gps) return setMessage("Please enable location (GPS) first.")
    if (!faceImage) return setMessage("Please capture a face first.")
    setWorking(true)
    setMessage(null)
    try {
      const res = await api.post("/attendance/check-in", {
        latitude: gps.latitude,
        longitude: gps.longitude,
        location_accuracy: gps.accuracy,
        face_image: faceImage,
      })
      setMessage(res.data?.message || "Checked in.")
      setVerdict("face_ok")
      await loadTodayAndHistory()
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      const reason = extractReason(detail)
      setMessage((reason && REASON_MESSAGES[reason]) || (typeof detail === "string" ? detail : "Check-in failed."))
      setVerdict("error")
    } finally {
      setWorking(false)
    }
  }

  const handleCheckOut = async () => {
    if (!gps) return setMessage("Please enable location (GPS) first.")
    if (!faceImage) return setMessage("Please capture a face first.")
    setWorking(true)
    setMessage(null)
    try {
      const res = await api.post("/attendance/check-out", {
        latitude: gps.latitude,
        longitude: gps.longitude,
        location_accuracy: gps.accuracy,
        face_image: faceImage,
      })
      setMessage(res.data?.message || "Checked out.")
      await loadTodayAndHistory()
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      const reason = extractReason(detail)
      setMessage((reason && REASON_MESSAGES[reason]) || (typeof detail === "string" ? detail : "Check-out failed."))
      setVerdict("error")
    } finally {
      setWorking(false)
    }
  }

  const verdictColor =
    verdict === "face_ok"
      ? "text-green-600"
      : verdict === "face_fail" || verdict === "error"
        ? "text-red-600"
        : verdict === "scanning"
          ? "text-primary"
          : "text-muted-foreground"

  return (
    <div className="space-y-6 p-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Attendance</h1>
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <ScanFace className="h-4 w-4" />
          <span>{user ? `${user.first_name} ${user.last_name}` : "Employee"}</span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Camera className="h-5 w-5" /> Live Camera Verification
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="relative aspect-video w-full overflow-hidden rounded-md border bg-black">
              <video
                ref={videoRef}
                autoPlay
                muted
                playsInline
                onLoadedMetadata={() => setVideoReady(true)}
                onError={() => setCameraError("Unable to play video stream.")}
                className="h-full w-full object-cover"
              />
              {!cameraActive && !faceImage && (
                <div className="absolute inset-0 flex items-center justify-center text-sm text-white/70">
                  Camera preview (start camera to capture your face)
                </div>
              )}
            </div>

            <div className="flex flex-wrap gap-2 items-end">
              <Button onClick={startCamera} disabled={working}>
                <Camera className="mr-2 h-4 w-4" /> Start camera
              </Button>
              <Button variant="outline" onClick={handleCapture} disabled={working || !videoReady}>
                <ScanFace className="mr-2 h-4 w-4" /> Capture face
              </Button>
              <Button variant="outline" onClick={handleVerify} disabled={working || !faceImage}>
                <ScanFace className="mr-2 h-4 w-4" /> Verify face
              </Button>
              <Button variant="ghost" onClick={stopCamera} disabled={working}>
                Stop camera
              </Button>
              {faceRegistered && (
                <span className="ml-2 text-xs font-medium text-green-600 bg-green-50 rounded px-2 py-1">
                  Face registered
                </span>
              )}
            </div>

            <div className="flex items-center gap-2 text-sm">
              <span className={verdictColor}>
                {verdict === "face_ok" && <CheckCircle2 className="inline h-4 w-4 mr-1" />}
                {(verdict === "face_fail" || verdict === "error") && <XCircle className="inline h-4 w-4 mr-1" />}
                {verdict === "scanning" && <Loader2 className="inline h-4 w-4 mr-1 animate-spin" />}
                {verdict === "idle" && "Idle"}
              </span>
              {message && <span className="text-muted-foreground">— {message}</span>}
            </div>
            {cameraError && <p className="text-sm text-red-600">Camera: {cameraError}</p>}

            <div className="rounded-md bg-muted/50 p-3 text-sm">
              <p className="font-medium mb-1">Camera diagnostics</p>
              {cameraInfo ? (
                <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
                  <span className="text-muted-foreground">Status</span>
                  <span>{cameraInfo.status}</span>
                  <span className="text-muted-foreground">Camera label</span>
                  <span className="truncate">{cameraInfo.deviceLabel || "—"}</span>
                  <span className="text-muted-foreground">Requested resolution</span>
                  <span>{cameraInfo.requestedWidth}×{cameraInfo.requestedHeight}</span>
                  <span className="text-muted-foreground">Actual camera resolution</span>
                  <span>{cameraInfo.actualWidth}×{cameraInfo.actualHeight}</span>
                  <span className="text-muted-foreground">Video dimensions</span>
                  <span>{cameraInfo.videoWidth}×{cameraInfo.videoHeight}</span>
                  <span className="text-muted-foreground">Captured image dimensions</span>
                  <span>{cameraInfo.capturedWidth || "—"}×{cameraInfo.capturedHeight || "—"}</span>
                  <span className="text-muted-foreground">At requested resolution</span>
                  <span>{cameraInfo.atRequested ? "Yes" : "No (browser fallback)"}</span>
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">Start the camera to see diagnostics.</p>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <MapPin className="h-5 w-5" /> Location & Actions
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <Button onClick={requestGps} variant="outline" className="w-full">
              Enable GPS location
            </Button>
            {gps ? (
              <div className="text-sm">
                <p>Latitude: {gps.latitude.toFixed(6)}</p>
                <p>Longitude: {gps.longitude.toFixed(6)}</p>
                <p>Accuracy: ±{Math.round(gps.accuracy)} m</p>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">No GPS fix yet.</p>
            )}
            {gpsError && <p className="text-sm text-red-600">GPS: {gpsError}</p>}

            <div className="space-y-2">
              <Button onClick={handleCheckIn} disabled={working || !gps || !faceImage} className="w-full">
                {working && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                Check in
              </Button>
              <Button
                onClick={handleCheckOut}
                disabled={working || !gps || !faceImage || !!today?.check_out_time}
                variant="outline"
                className="w-full"
              >
                Check out
              </Button>
            </div>

            <div className="rounded-md bg-muted/50 p-3 text-sm">
              <p className="font-medium">Today's status</p>
              {today ? (
                <>
                  <p>In: {today.check_in_time ? new Date(today.check_in_time).toLocaleString() : "—"}</p>
                  <p>Out: {today.check_out_time ? new Date(today.check_out_time).toLocaleString() : "—"}</p>
                  <p>Minutes: {today.total_work_minutes}</p>
                </>
              ) : (
                <p className="text-muted-foreground">Not checked in today.</p>
              )}
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <History className="h-5 w-5" /> Attendance History
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-muted-foreground border-b">
                  <th className="py-2">Date</th>
                  <th className="py-2">Check-in</th>
                  <th className="py-2">Check-out</th>
                  <th className="py-2">Minutes</th>
                  <th className="py-2">Method</th>
                </tr>
              </thead>
              <tbody>
                {history.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-4 text-muted-foreground">No attendance records yet.</td>
                  </tr>
                )}
                {history.map((r) => (
                  <tr key={r.id} className="border-b">
                    <td className="py-2">{r.attendance_date}</td>
                    <td className="py-2">{r.check_in_time ? new Date(r.check_in_time).toLocaleTimeString() : "—"}</td>
                    <td className="py-2">{r.check_out_time ? new Date(r.check_out_time).toLocaleTimeString() : "—"}</td>
                    <td className="py-2">{r.total_work_minutes}</td>
                    <td className="py-2">{r.verification_method}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      <p className="text-xs text-muted-foreground">
        Liveness is an experimental single-frame heuristic and is not a reliable
        presentation-attack detection. Face matching is separate from liveness.
        Your face profile is enrolled by HR/Admin from a photograph; this page
        uses the live webcam only to verify you at check-in/out. You cannot
        enroll your own face from here.
      </p>
    </div>
  )
}
