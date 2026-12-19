"use client"

import React, { useEffect, useState } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { BarChart3, Users, Clock, Shield, Users as UsersIcon, Activity } from "lucide-react"
import { api } from "@/lib/api"
import { useAuth } from "@/contexts/auth-context"

interface RecentAuditEntry {
  id: number
  action: string
  entity_type: string
  entity_id: string | null
  description: string
  employee_name: string | null
  ip_address: string | null
  created_at: string
}

interface AdminStats {
  total_employees: number
  active_employees: number
  inactive_employees: number
  active_sessions: number
  department_breakdown: Array<{ department: string; count: number }>
  recent_registrations: Array<{ id: number; first_name: string; last_name: string; email: string; created_at: string }>
  recent_activities: RecentAuditEntry[]
  role_distribution: Array<{ role: string; count: number }>
}

export default function AdminDashboard() {
  const { user } = useAuth()
  const [stats, setStats] = useState<AdminStats | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadDashboardData()
  }, [])

  async function loadDashboardData() {
    try {
      const response = await api.get("/employees/stats")
      setStats(response.data)
    } catch (err) {
      console.error("Failed to load admin dashboard", err)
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

  if (!stats) {
    return <div className="text-center text-muted-foreground">No data available</div>
  }

  const initials = user
    ? `${user.first_name.charAt(0)}${user.last_name.charAt(0)}`
    : "SA"

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Admin Dashboard</h1>
        <div className="flex items-center gap-2">
          <span className="relative flex h-8 w-8 rounded-full">
            <span className="absolute inline-flex h-full w-full rounded-full bg-primary opacity-75 animate-pulse" />
            <span className="relative inline-flex h-8 w-8 rounded-full bg-background border border-background/50 p-1">
              <span className="flex h-6 w-6 rounded-full items-center justify-center bg-primary text-primary-foreground text-xs font-bold">
                {initials}
              </span>
            </span>
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <div className="space-y-1">
              <CardTitle className="text-sm font-medium">Total Employees</CardTitle>
              <p className="text-xs text-muted-foreground">All staff</p>
            </div>
            <UsersIcon className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold">{stats.total_employees}</div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <div className="space-y-1">
              <CardTitle className="text-sm font-medium">Active Employees</CardTitle>
              <p className="text-xs text-muted-foreground">Currently working</p>
            </div>
            <Clock className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-green-600">{stats.active_employees}</div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <div className="space-y-1">
              <CardTitle className="text-sm font-medium">Active Sessions</CardTitle>
              <p className="text-xs text-muted-foreground">Non-revoked, unexpired logins</p>
            </div>
            <Activity className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold">{stats.active_sessions}</div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <div className="space-y-1">
              <CardTitle className="text-sm font-medium">Inactive Employees</CardTitle>
              <p className="text-xs text-muted-foreground">Not active</p>
            </div>
            <Shield className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-bold text-muted">{stats.inactive_employees}</div>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Department Breakdown</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {stats.department_breakdown.map((dept) => (
                <div key={dept.department} className="flex items-center justify-between">
                  <span className="text-sm">{dept.department}</span>
                  <span className="text-sm font-medium">{dept.count}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Registrations</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {stats.recent_registrations.map((emp) => (
                <div key={emp.id} className="flex items-center justify-between p-2 rounded-lg bg-muted/50">
                  <div>
                    <p className="text-sm font-medium">{emp.first_name} {emp.last_name}</p>
                    <p className="text-xs text-muted-foreground">{emp.email}</p>
                  </div>
                  <span className="text-xs text-muted-foreground">{new Date(emp.created_at).toLocaleDateString()}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Recent Activities</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {stats.recent_activities.length > 0 ? (
                stats.recent_activities.map((entry) => (
                  <div key={entry.id} className="flex items-start gap-3 p-2 rounded-lg bg-muted/50">
                    <Activity className="h-4 w-4 text-primary shrink-0 mt-0.5" />
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium">{entry.description}</p>
                      <p className="text-xs text-muted-foreground">
                        {entry.employee_name || "System"}
                        {entry.ip_address ? ` · ${entry.ip_address}` : ""}
                        {" · "}
                        {new Date(entry.created_at).toLocaleString()}
                      </p>
                    </div>
                  </div>
                ))
              ) : (
                <p className="text-sm text-muted-foreground">No recent activities.</p>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Role Distribution</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {stats.role_distribution.map((role) => (
                <div key={role.role} className="flex items-center justify-between">
                  <span className="text-sm">{role.role}</span>
                  <span className="text-sm font-medium">{role.count}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
