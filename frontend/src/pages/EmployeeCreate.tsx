"use client"

import React, { useState } from "react"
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
import { User, Mail, Phone, Building2, Badge as BadgeIcon, Clock, ArrowLeft } from "lucide-react"
import { api } from "@/lib/api"

const employeeSchema = z.object({
  employee_id: z.string().min(3, "Employee ID is required"),
  first_name: z.string().min(1, "First name is required"),
  last_name: z.string().min(1, "Last name is required"),
  email: z.string().email("Invalid email"),
  phone: z.string().optional(),
  password: z.string().min(8, "Password must be at least 8 characters"),
  department: z.string().optional(),
  designation: z.string().optional(),
  date_of_joining: z.string().optional(),
  reporting_manager_id: z.string().optional(),
})

export default function EmployeeCreate() {
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<z.infer<typeof employeeSchema>>({
    resolver: zodResolver(employeeSchema),
  })

  const onSubmit = async (data: z.infer<typeof employeeSchema>) => {
    setLoading(true)
    setError(null)
    try {
      await api.post("/employees/", {
        ...data,
        reporting_manager_id: data.reporting_manager_id ? parseInt(data.reporting_manager_id) : undefined,
      })
      window.location.href = "/employees"
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to create employee")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link to="/employees">
          <Button variant="outline" size="sm" className="h-9 w-9">
            <ArrowLeft className="h-5 w-5" />
          </Button>
        </Link>
        <div>
          <h1 className="text-2xl font-bold">Create Employee</h1>
          <p className="text-muted-foreground">Add a new employee to the system</p>
        </div>
      </div>

      <Card className="w-full lg:w-[600px]">
        <CardHeader>
          <CardTitle>Employee Information</CardTitle>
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
                <Label htmlFor="employee_id">Employee ID</Label>
                <Input
                  id="employee_id"
                  placeholder="EMP-0001"
                  {...register("employee_id")}
                  className={cn(errors.employee_id ? "border-destructive" : "")}
                />
                {errors.employee_id && <p className="text-xs text-destructive">{errors.employee_id.message}</p>}
              </div>
              <div className="space-y-2">
                <Label htmlFor="first_name">First Name</Label>
                <Input
                  id="first_name"
                  placeholder="John"
                  {...register("first_name")}
                  className={cn(errors.first_name ? "border-destructive" : "")}
                />
                {errors.first_name && <p className="text-xs text-destructive">{errors.first_name.message}</p>}
              </div>
              <div className="space-y-2">
                <Label htmlFor="last_name">Last Name</Label>
                <Input
                  id="last_name"
                  placeholder="Doe"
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
                  placeholder="john@company.com"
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
                  placeholder="+1 (555) 000-0000"
                  {...register("phone")}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="password">Password</Label>
                <Input
                  id="password"
                  type="password"
                  placeholder="••••••••"
                  {...register("password")}
                  className={cn(errors.password ? "border-destructive" : "")}
                />
                {errors.password && <p className="text-xs text-destructive">{errors.password.message}</p>}
              </div>
            </div>
            <div className="grid grid-cols-2 gap-6">
              <div className="space-y-2">
                <Label htmlFor="department">Department</Label>
                <Input
                  id="department"
                  placeholder="Engineering"
                  {...register("department")}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="designation">Designation</Label>
                <Input
                  id="designation"
                  placeholder="Software Engineer"
                  {...register("designation")}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="date_of_joining">Joining Date</Label>
                <Input
                  id="date_of_joining"
                  type="date"
                  {...register("date_of_joining")}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="reporting_manager_id">Reporting Manager</Label>
                <Select
                  {...register("reporting_manager_id")}
                >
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
          </form>
        </CardContent>
        <CardFooter>
          <Button type="submit" form="employee-form" className="w-full bg-primary text-primary-foreground hover:bg-primary/90 disabled:opacity-70" disabled={loading}>
            {loading ? "Creating..." : "Create Employee"}
          </Button>
        </CardFooter>
      </Card>
    </div>
  )
}
