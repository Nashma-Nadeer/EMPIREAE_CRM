"use client"

import React, { useState, useEffect } from "react"
import { useParams } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Avatar, AvatarImage, AvatarFallback } from "@/components/ui/avatar"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { User, Mail, Phone, Building2, Badge as BadgeIcon, Clock, Shield, Image as ImageIcon } from "lucide-react"
import { api } from "@/lib/api"

interface EmployeeDetail {
  id: number
  employee_id: string
  first_name: string
  last_name: string
  email: string
  phone: string | null
  department: string | null
  designation: string | null
  date_of_joining: string | null
  employment_status: string
  is_active: boolean
  reporting_manager_id: number | null
  profile_photo_url: string | null
  mfa_enabled: boolean
  email_verified: boolean
  roles: Array<{ name: string; is_active: boolean }>
  created_at: string
  updated_at: string
}

export default function EmployeeProfile() {
  const { id } = useParams()
  const [employee, setEmployee] = useState<EmployeeDetail | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadEmployee()
  }, [id])

  async function loadEmployee() {
    try {
      const response = await api.get(`/employees/${id}`)
      setEmployee(response.data)
    } catch (err) {
      console.error("Failed to load employee", err)
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
      </div>
    )
  }

  if (!employee) {
    return <div className="text-center text-muted-foreground">Employee not found</div>
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Employee Profile</h1>
        <Button variant="outline" asChild>
          <a href="/employees">Back to directory</a>
        </Button>
      </div>

      <Card>
        <CardHeader>
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
            <div className="flex items-center gap-4">
              <Avatar className="h-24 w-24">
                {employee.profile_photo_url ? (
                  <AvatarImage src={employee.profile_photo_url} />
                ) : (
                  <AvatarFallback>
                    {employee.first_name[0]}{employee.last_name[0]}
                  </AvatarFallback>
                )}
              </Avatar>
              <div>
                <h2 className="text-2xl font-bold">{employee.first_name} {employee.last_name}</h2>
                <p className="text-sm text-muted-foreground">{employee.employee_id}</p>
              </div>
            </div>
            <div className="flex gap-2">
              <Button
                variant={employee.is_active ? "destructive" : "default"}
                onClick={() => {}}
              >
                {employee.is_active ? "Deactivate" : "Reactivate"}
              </Button>
              <Button variant="outline" asChild>
                <a href={`/employees/${id}/edit`}>Edit</a>
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="space-y-4">
            <div className="flex items-center gap-3 p-3 rounded-lg bg-muted/50">
              <Mail className="h-4 w-4 text-muted-foreground" />
              <div>
                <p className="text-xs text-muted-foreground">Email</p>
                <p className="font-medium">{employee.email}</p>
              </div>
            </div>
            <div className="flex items-center gap-3 p-3 rounded-lg bg-muted/50">
              <Phone className="h-4 w-4 text-muted-foreground" />
              <div>
                <p className="text-xs text-muted-foreground">Phone</p>
                <p className="font-medium">{employee.phone || "Not provided"}</p>
              </div>
            </div>
            <div className="flex items-center gap-3 p-3 rounded-lg bg-muted/50">
              <Building2 className="h-4 w-4 text-muted-foreground" />
              <div>
                <p className="text-xs text-muted-foreground">Department</p>
                <p className="font-medium">{employee.department || "Not assigned"}</p>
              </div>
            </div>
            <div className="flex items-center gap-3 p-3 rounded-lg bg-muted/50">
              <BadgeIcon className="h-4 w-4 text-muted-foreground" />
              <div>
                <p className="text-xs text-muted-foreground">Designation</p>
                <p className="font-medium">{employee.designation || "Not assigned"}</p>
              </div>
            </div>
          </div>
          <div className="space-y-4">
            <div className="flex items-center gap-3 p-3 rounded-lg bg-muted/50">
              <Shield className="h-4 w-4 text-muted-foreground" />
              <div>
                <p className="text-xs text-muted-foreground">MFA</p>
                <Badge variant={employee.mfa_enabled ? "default" : "secondary"}>
                  {employee.mfa_enabled ? "Enabled" : "Disabled"}
                </Badge>
              </div>
            </div>
            <div className="flex items-center gap-3 p-3 rounded-lg bg-muted/50">
              <BadgeIcon className="h-4 w-4 text-muted-foreground" />
              <div>
                <p className="text-xs text-muted-foreground">Email Verified</p>
                <Badge variant={employee.email_verified ? "default" : "secondary"}>
                  {employee.email_verified ? "Yes" : "No"}
                </Badge>
              </div>
            </div>
            <div className="flex items-center gap-3 p-3 rounded-lg bg-muted/50">
              <Clock className="h-4 w-4 text-muted-foreground" />
              <div>
                <p className="text-xs text-muted-foreground">Employment Status</p>
                <Badge>{employee.employment_status}</Badge>
              </div>
            </div>
            <div className="flex items-center gap-3 p-3 rounded-lg bg-muted/50">
              <Clock className="h-4 w-4 text-muted-foreground" />
              <div>
                <p className="text-xs text-muted-foreground">Joined</p>
                <p className="font-medium">{new Date(employee.created_at).toLocaleDateString()}</p>
              </div>
            </div>
          </div>
        </CardContent>
        <CardFooter>
          <div className="flex items-center gap-4">
            <span className="text-sm font-medium">Roles:</span>
            <div className="flex gap-2">
              {employee.roles.map((role) => (
                <Badge key={role.name} variant={role.is_active ? "secondary" : "outline"}>
                  {role.name}
                </Badge>
              ))}
            </div>
          </div>
        </CardFooter>
      </Card>

      <Tabs defaultValue="activities">
        <TabsList className="w-full">
          <TabsTrigger value="activities">Activities</TabsTrigger>
          <TabsTrigger value="sessions">Sessions</TabsTrigger>
        </TabsList>
        <TabsContent value="activities" className="mt-4">
          <Card>
            <CardHeader>
              <CardTitle>Recent Activities</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Action</TableHead>
                    <TableHead>Date</TableHead>
                    <TableHead>Details</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  <TableRow>
                    <TableCell>Account created</TableCell>
                    <TableCell>{new Date(employee.created_at).toLocaleDateString()}</TableCell>
                    <TableCell className="text-sm text-muted-foreground">Initial account setup</TableCell>
                  </TableRow>
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="sessions" className="mt-4">
          <div className="text-sm text-muted-foreground">Session management coming soon.</div>
        </TabsContent>
      </Tabs>
    </div>
  )
}
