"use client"

import React, { useState, useEffect } from "react"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import * as z from "zod"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow, TableCaption } from "@/components/ui/table"
import { Badge } from "@/components/ui/badge"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Search, Plus, Filter, Clock, User, Mail, Phone, Building2, Badge as BadgeIcon } from "lucide-react"
import { api } from "@/lib/api"

const filterSchema = z.object({
  search: z.string().optional(),
  department: z.string().optional(),
  designation: z.string().optional(),
  employment_status: z.string().optional(),
  is_active: z.string().optional(),
})

interface EmployeeItem {
  id: number
  employee_id: string
  first_name: string
  last_name: string
  email: string
  phone: string | null
  department: string | null
  designation: string | null
  employment_status: string
  is_active: boolean
  created_at: string
}

export default function EmployeeDirectory() {
  const [employees, setEmployees] = useState<EmployeeItem[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(20)
  const [loading, setLoading] = useState(false)
  const [totalPages, setTotalPages] = useState(0)

  const {
    register,
    handleSubmit,
    watch,
    reset,
    formState: { errors },
  } = useForm<z.infer<typeof filterSchema>>({
    resolver: zodResolver(filterSchema),
    defaultValues: {
      search: "",
      department: "",
      designation: "",
      employment_status: "",
      is_active: "",
    },
  })

  const search = watch("search")
  const department = watch("department")
  const designation = watch("designation")
  const employment_status = watch("employment_status")
  const is_active = watch("is_active")

  useEffect(() => {
    loadEmployees()
  }, [search, department, designation, employment_status, is_active, page, pageSize])

  async function loadEmployees() {
    setLoading(true)
    try {
      const response = await api.get("/employees/", {
        params: {
          page,
          page_size: pageSize,
          search: search || undefined,
          department: department || undefined,
          designation: designation || undefined,
          employment_status: employment_status || undefined,
          is_active: is_active === "" ? undefined : is_active === "true",
        },
      })
      setEmployees(response.data.items)
      setTotal(response.data.total)
      setTotalPages(response.data.total_pages)
    } catch (err) {
      console.error("Failed to load employees", err)
    } finally {
      setLoading(false)
    }
  }

  const handlePageChange = (newPage: number) => {
    setPage(newPage)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Employee Directory</h1>
          <p className="text-muted-foreground">Manage employee records</p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            asChild
            variant="default"
          >
            <Plus className="h-4 w-4 mr-2" /> Add Employee
          </Button>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Filters</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 md:grid-cols-4 gap-4 pb-2">
          <form onSubmit={handleSubmit(() => {})} className="space-y-2">
            <div className="space-y-2">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder="Search employees..."
                {...register("search")}
                className="pl-9"
              />
            </div>
          </form>
          <div className="space-y-2">
            <Select
              onValueChange={(value) => {}}
              {...register("department")}
            >
              <SelectTrigger className="w-[200px]">
                <SelectValue placeholder="Department" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="Engineering">Engineering</SelectItem>
                <SelectItem value="HR">Human Resources</SelectItem>
                <SelectItem value="Sales">Sales</SelectItem>
                <SelectItem value="Marketing">Marketing</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Select
              {...register("employment_status")}
            >
              <SelectTrigger className="w-[200px]">
                <SelectValue placeholder="Status" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="active">Active</SelectItem>
                <SelectItem value="inactive">Inactive</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <Button
            type="button"
            onClick={() => {
              reset({
                search: "",
                department: "",
                designation: "",
                employment_status: "",
                is_active: "",
              })
              setPage(1)
            }}
            variant="outline"
          >
            <Clock className="h-4 w-4 mr-2" /> Reset
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Employees ({total})</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Employee ID</TableHead>
                  <TableHead>Name</TableHead>
                  <TableHead>Email</TableHead>
                  <TableHead>Phone</TableHead>
                  <TableHead>Department</TableHead>
                  <TableHead>Designation</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Joined</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {employees.length > 0 ? (
                  employees.map((emp) => (
                    <TableRow key={emp.id}>
                      <TableCell className="font-medium">{emp.employee_id}</TableCell>
                      <TableCell>
                        <div className="font-medium">{emp.first_name} {emp.last_name}</div>
                      </TableCell>
                      <TableCell>
                        <Mail className="h-4 w-4 text-muted-foreground mr-1 inline" /> {emp.email}
                      </TableCell>
                      <TableCell>
                        <Phone className="h-4 w-4 text-muted-foreground mr-1 inline" /> {emp.phone || "—"}
                      </TableCell>
                      <TableCell>
                        <Building2 className="h-4 w-4 text-muted-foreground mr-1 inline" /> {emp.department || "—"}
                      </TableCell>
                      <TableCell>{emp.designation || "—"}</TableCell>
                      <TableCell>
                        <Badge variant={emp.is_active ? "default" : "secondary"}>
                          {emp.is_active ? "Active" : "Inactive"}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        <Clock className="h-4 w-4 text-muted-foreground mr-1 inline" />{" "}
                        {new Date(emp.created_at).toLocaleDateString()}
                      </TableCell>
                      <TableCell className="text-right">
                        <Button
                          variant="ghost"
                          size="sm"
                          asChild
                        >
                          <a href={`/employees/${emp.id}`}>
                            <User className="h-4 w-4" /> View
                          </a>
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))
                ) : (
                  <TableRow>
                    <TableCell colSpan={9} className="text-center text-muted-foreground py-8">
                      No employees found.
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
              <TableCaption>
                Page {page} of {totalPages}
              </TableCaption>
            </Table>
          </div>
        </CardContent>
        <CardFooter className="flex justify-between items-center">
          <Button
            variant="outline"
            size="sm"
            onClick={() => handlePageChange(page - 1)}
            disabled={page === 1}
          >
            Previous
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => handlePageChange(page + 1)}
            disabled={page === totalPages}
          >
            Next
          </Button>
        </CardFooter>
      </Card>
    </div>
  )
}
