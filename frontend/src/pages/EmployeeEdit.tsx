"use client"

import React, { useState, useEffect } from "react"
import { useParams, useNavigate } from "react-router-dom"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import * as z from "zod"
import { cn } from "@/lib/utils"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Link } from "react-router-dom"
import { User, Mail, Phone, Building2, Badge as BadgeIcon, Clock, ArrowLeft, Save } from "lucide-react"
import { api } from "@/lib/api"

const employeeSchema = z.object({
  first_name: z.string().min(1, "First name is required"),
  last_name: z.string().min(1, "Last name is required"),
  email: z.string().email("Invalid email"),
  phone: z.string().optional(),
  department: z.string().optional(),
  designation: z.string().optional(),
  employment_status: z.string().optional(),
  is_active: z.boolean().optional(),
  reporting_manager_id: z.string().optional(),
})

export default function EmployeeEdit() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [employee, setEmployee] = useState<any>(null)

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<z.infer<typeof employeeSchema>>({
    resolver: zodResolver(employeeSchema),
  })

  useEffect(() => {
    loadEmployee()
  }, [id])

  async function loadEmployee() {
    try {
      const response = await api.get(`/employees/${id}`)
      setEmployee(response.data)
      reset({
        first_name: response.data.first_name,
        last_name: response.data.last_name,
        email: response.data.email,
        phone: response.data.phone || "",
        department: response.data.department || "",
        designation: response.data.designation || "",
        employment_status: response.data.employment_status,
        is_active: response.data.is_active,
        reporting_manager_id: response.data.reporting_manager_id?.toString() || "",
      })
    } catch (err) {
      console.error("Failed to load employee", err)
    }
  }

  const onSubmit = async (data: z.infer<typeof employeeSchema>) => {
    setLoading(true)
    setError(null)
    try {
      await api.patch(`/employees/${id}`, {
        ...data,
        reporting_manager_id: data.reporting_manager_id ? parseInt(data.reporting_manager_id) : undefined,
      })
      navigate(`/employees/${id}`)
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to update employee")
    } finally {
      setLoading(false)
    }
  }

  if (!employee) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link to={`/employees/${id}`}>
          <Button variant="outline" size="sm" className="h-9 w-9">
            <ArrowLeft className="h-5 w-5" />
          </Button>
        </Link>
        <div>
          <h1 className="text-2xl font-bold">Edit Employee</h1>
          <p className="text-muted-foreground">Update employee information</p>
        </div>
      </div>

      <Card className="w-full lg:w-[600px]">
        <CardHeader>
          <CardTitle>{employee.first_name} {employee.last_name}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          {error && (
            <div className="rounded-md bg-destructive/10 p-3 border border-destructive/20 text-sm text-destructive">
              {error}
            </div>
          )}
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
            <div className="grid grid-cols-2 gap-6">
              <div className="space-y-2">
                <Label htmlFor="first_name">First Name</Label>
                <Input
                  id="first_name"
                  {...register("first_name")}
                  className={cn(errors.first_name ? "border-destructive" : "")}
                />
                {errors.first_name && <p className="text-xs text-destructive">{errors.first_name.message}</p>}
              </div>
              <div className="space-y-2">
                <Label htmlFor="last_name">Last Name</Label>
                <Input
                  id="last_name"
                  {...register("last_name")}
                  className={cn(errors.last_name ? "border-destructive" : "")}
                />
                {errors.last_name && <p className="text-xs text-destructive">{errors.last_name.message}</p>}
              </div>
              <div className="space-y-2">
                <Label htmlFor="email">Email</Label>
                <Input
                  id="email"
                  type="email"
                  {...register("email")}
                  className={cn(errors.email ? "border-destructive" : "")}
                />
                {errors.email && <p className="text-xs text-destructive">{errors.email.message}</p>}
              </div>
              <div className="space-y-2">
                <Label htmlFor="phone">Phone</Label>
                <Input
                  id="phone"
                  type="tel"
                  {...register("phone")}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="department">Department</Label>
                <Input
                  id="department"
                  {...register("department")}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="designation">Designation</Label>
                <Input
                  id="designation"
                  {...register("designation")}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="employment_status">Employment Status</Label>
                <Select {...register("employment_status")}>
                  <SelectTrigger>
                    <SelectValue placeholder="Select status" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="active">Active</SelectItem>
                    <SelectItem value="inactive">Inactive</SelectItem>
                    <SelectItem value="on_leave">On Leave</SelectItem>
                    <SelectItem value="terminated">Terminated</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="reporting_manager_id">Reporting Manager</Label>
                <Select {...register("reporting_manager_id")}>
                  <SelectTrigger>
                    <SelectValue placeholder="Select manager" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="1">John Smith - Engineering Manager</SelectItem>
                    <SelectItem value="2">Sarah Johnson - HR Manager</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <input
                id="is_active"
                type="checkbox"
                {...register("is_active")}
                className="h-4 w-4 rounded border-gray-300 text-primary focus:ring-primary"
              />
              <Label htmlFor="is_active" className="text-sm">
                Active
              </Label>
            </div>
          </form>
        </CardContent>
        <CardFooter>
          <Button type="submit" form="employee-form" className="w-full bg-primary text-primary-foreground hover:bg-primary/90 disabled:opacity-70" disabled={loading}>
            <Save className="h-4 w-4 mr-2" /> {loading ? "Saving..." : "Save Changes"}
          </Button>
        </CardFooter>
      </Card>
    </div>
  )
}
