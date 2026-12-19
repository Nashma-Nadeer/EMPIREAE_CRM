"use client"

import React, { useCallback, useEffect, useRef, useState } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Badge } from "@/components/ui/badge"
import {
  Camera,
  Upload,
  CheckCircle2,
  XCircle,
  Loader2,
  UserPlus,
  RefreshCw,
} from "lucide-react"
import { api } from "@/lib/api"
import { useAuth } from "@/contexts/auth-context"

interface EmployeeItem {
  id: number
  employee_id: string
  first_name: string
  last_name: string
  email: string
  is_active: boolean
}

type ActionResult =
  | { type: "idle" }
  | { type: "success"; message: string; detail?: string }
  | { type: "error"; message: string }

export default function FaceRegistrationPage() {
  const { user } = useAuth()
  const fileInputRef = useRef<HTMLInputElement>(null)

  const [employees, setEmployees] = useState<EmployeeItem[]>([])
  const [selectedEmployeeId, setSelectedEmployeeId] = useState<string>("")
  const [photo, setPhoto] = useState<string | null>(null)
  const [consentGiven, setConsentGiven] = useState(false)
  const [result, setResult] = useState<ActionResult>({ type: "idle" })
  const [working, setWorking] = useState(false)
  const [replacing, setReplacing] = useState(false)

  const loadEmployees = useCallback(async () => {
    try {
      const res = await api.get("/employees/", { params: { page_size: 100, is_active: true } })
      const items: EmployeeItem[] = res.data?.items || []
      setEmployees(items)
      if (items.length > 0 && !selectedEmployeeId) {
        setSelectedEmployeeId(String(items[0].id))
      }
    } catch (err) {
      setResult({ type: "error", message: "Failed to load employee list." })
    }
  }, [selectedEmployeeId])

  useEffect(() => {
    loadEmployees()
  }, [loadEmployees])

  const handlePhotoChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    setResult({ type: "idle" })
    if (!file) {
      setPhoto(null)
      return
    }
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      setPhoto(null)
      setResult({ type: "error", message: "Please select a JPEG, PNG or WebP image." })
      return
    }
    if (file.size > 5 * 1024 * 1024) {
      setPhoto(null)
      setResult({ type: "error", message: "Image must be under 5 MB." })
      return
    }
    const reader = new FileReader()
    reader.onload = () => setPhoto(reader.result as string)
    reader.readAsDataURL(file)
  }

  const submitRegistration = useCallback(async (mode: "register" | "replace") => {
    const employeeId = Number(selectedEmployeeId)
    if (!employeeId) {
      setResult({ type: "error", message: "Select an employee first." })
      return
    }
    if (!photo) {
      setResult({ type: "error", message: "Select a photograph of the employee first." })
      return
    }
    if (!consentGiven) {
      setResult({ type: "error", message: "Employee biometric consent is required." })
      return
    }

    setWorking(true)
    setResult({ type: "idle" })
    try {
      const blob = dataUrlToBlob(photo)
      const fd = new FormData()
      fd.append("consent", "true")
      fd.append("image", blob, "employee_photo.jpg")

      const url = mode === "register" ? `/face/register/${employeeId}` : `/face/replace/${employeeId}`
      // Send multipart/form-data explicitly. The axios instance must not force
      // application/json (it would prevent FastAPI from parsing the form fields).
      const res = await api.post(url, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      setResult({
        type: "success",
        message: mode === "register"
          ? (res.data?.message || "Employee face registered successfully. Original photograph discarded.")
          : (res.data?.message || "Employee face replaced successfully. Original photograph discarded."),
        detail: res.data?.status ? `Status: ${res.data.status}` : undefined,
      })
    } catch (err: any) {
      const status = err?.response?.status
      const detail = err?.response?.data?.detail
      let message = mode === "register" ? "Face registration failed." : "Face replacement failed."
      if (status === 409) {
        message = typeof detail === "string" ? detail : "A face profile already exists. Use replacement to update it."
      } else if (status === 403) {
        message = "You do not have permission to manage face enrollment."
      } else if (status === 404) {
        message = typeof detail === "string" ? detail : "Employee or face profile not found."
      } else if (status === 422) {
        // Surface FastAPI's field-level validation errors (e.g. missing/misnamed
        // form fields) instead of a generic message.
        const detail = err?.response?.data?.detail
        if (Array.isArray(detail)) {
          message = detail
            .map((d: any) => `${d?.loc?.join(".") || "field"}: ${d?.msg}`)
            .join("; ")
        } else if (typeof detail === "string") {
          message = detail
        } else {
          message = "Invalid request. Ensure a clear single-face photograph was provided."
        }
      } else if (typeof detail === "string") {
        message = detail
      }
      setResult({ type: "error", message })
    } finally {
      setWorking(false)
    }
  }, [selectedEmployeeId, photo, consentGiven])

  const resetForm = () => {
    setPhoto(null)
    setConsentGiven(false)
    setResult({ type: "idle" })
    if (fileInputRef.current) fileInputRef.current.value = ""
  }

  return (
    <div className="space-y-6 p-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Face Registration (Photo Upload)</h1>
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <UserPlus className="h-4 w-4" />
          <span>HR/Admin only</span>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Camera className="h-5 w-5" /> Register / Replace Employee Face
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="employee">Employee</Label>
              <Select value={selectedEmployeeId} onValueChange={setSelectedEmployeeId}>
                <SelectTrigger id="employee" className="w-full">
                  <SelectValue placeholder="Select an employee" />
                </SelectTrigger>
                <SelectContent>
                  {employees.map((emp) => (
                    <SelectItem key={emp.id} value={String(emp.id)}>
                      {emp.employee_id} — {emp.first_name} {emp.last_name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="photo">Employee photograph</Label>
              <Input
                id="photo"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handlePhotoChange}
                disabled={working}
              />
            </div>
          </div>

          {photo && (
            <div className="space-y-2">
              <Label>Preview</Label>
              <div className="max-w-xs overflow-hidden rounded-md border bg-black">
                <img src={photo} alt="Employee photo preview" className="h-auto w-full object-cover" />
              </div>
            </div>
          )}

          <label className="flex items-center gap-2 cursor-pointer select-none text-sm">
            <input
              type="checkbox"
              checked={consentGiven}
              onChange={(e) => setConsentGiven(e.target.checked)}
              disabled={working}
              className="rounded"
            />
            I confirm the employee has given biometric consent and I have recorded it.
          </label>

          <div className="flex flex-wrap gap-2">
            <Button
              onClick={() => submitRegistration("register")}
              disabled={working || !photo || !consentGiven || !selectedEmployeeId}
            >
              {working && !replacing && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              <Upload className="mr-2 h-4 w-4" /> Register Face
            </Button>
            <Button
              variant="outline"
              onClick={() => submitRegistration("replace")}
              disabled={working || !photo || !consentGiven || !selectedEmployeeId}
            >
              {working && replacing && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              <RefreshCw className="mr-2 h-4 w-4" /> Replace Face
            </Button>
            <Button variant="ghost" onClick={resetForm} disabled={working}>
              Reset
            </Button>
          </div>

          {result.type === "success" && (
            <div className="flex items-start gap-2 rounded-md border border-green-300 bg-green-50 p-3 text-sm text-green-800">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p>{result.message}</p>
                {result.detail && <p className="text-xs">{result.detail}</p>}
              </div>
            </div>
          )}
          {result.type === "error" && (
            <div className="flex items-start gap-2 rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-800">
              <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <p>{result.message}</p>
            </div>
          )}

          <p className="text-xs text-muted-foreground">
            The original photograph is never stored — only the encrypted facial embedding
            is kept. Exactly one face must be present in the photograph. Replacement is
            only available to authorised HR/Admin users and is audited.
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Enrolled employees</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">
            Use the form above to enroll or replace an employee's face. Duplicate
            enrollment is blocked; replacement requires an audited HR/Admin action.
          </p>
        </CardContent>
      </Card>
    </div>
  )
}

function dataUrlToBlob(dataUrl: string): Blob {
  const [head, b64] = dataUrl.split(",")
  const mime = head.match(/data:([^;]+)/)?.[1] || "image/jpeg"
  const bin = atob(b64)
  const arr = new Uint8Array(bin.length)
  for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i)
  return new Blob([arr], { type: mime })
}