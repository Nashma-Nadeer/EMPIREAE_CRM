"use client"

import React, { useEffect, useState } from "react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { BarChart3, Users, Clock, Shield, Bell } from "lucide-react"
import { api } from "@/lib/api"
import { useAuth } from "@/contexts/auth-context"

interface EmployeeStats {
  total_employees: number
  active_employees: number
  inactive_employees: number
  department_breakdown: Array<{ department: string; count: number }>
  recent_registrations: Array<{ id: number; first_name: string; last_name: string; email: string; created_at: string }>
  role_distribution: Array<{ role: string; count: number }>
}

export default function EmployeeDashboard() {
  const { user } = useAuth()
  const [stats, setStats] = useState<EmployeeStats | null>(null)
  const [recentActivities, setRecentActivities] = useState<any[]>([])
  const [notifications, setNotifications] = useState<any[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadDashboardData()
  }, [])

  async function loadDashboardData() {
    try {
      const [profileResp, sessionsResp, statsResp] = await Promise.all([
        api.get("/auth/me"),
        api.get("/auth/sessions"),
        api.get("/employees/stats"),
      ])
      setStats(statsResp.data)
      setRecentActivities(sessionsResp.data?.slice(0, 5) || [])
    } catch (err) {
      console.error("Failed to load dashboard data", err)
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

  const initials = user
    ? `${user.first_name.charAt(0)}${user.last_name.charAt(0)}`
    : "JD"

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Employee Dashboard</h1>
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

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">Total Employees</CardTitle>
            <Users className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats?.total_employees || "--"}</div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">Active Sessions</CardTitle>
            <Clock className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats?.active_employees || "--"}</div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">MFA Status</CardTitle>
            <Shield className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {user?.mfa_enabled ? "Enabled" : "Disabled"}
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
            <div className="space-y-4">
              {recentActivities.length > 0 ? (
                recentActivities.map((activity) => (
                  <div key={activity.id} className="flex items-start gap-3">
                    <div className="w-2 h-2 rounded-full bg-primary shrink-0 mt-2" />
                    <div className="text-sm">
                      <p className="font-medium">{activity.action || activity.created_at}</p>
                      <p className="text-xs text-muted-foreground">{activity.created_at}</p>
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
            <CardTitle>Notifications</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {notifications.length > 0 ? (
                notifications.map((notification) => (
                  <div key={notification.id} className="flex items-start gap-3 p-3 rounded-lg bg-muted/50">
                    <Bell className="h-4 w-4 text-primary shrink-0 mt-0.5" />
                    <div className="text-sm">
                      <p className="font-medium">{notification.title}</p>
                      <p className="text-xs text-muted-foreground">{notification.message}</p>
                    </div>
                  </div>
                ))
              ) : (
                <p className="text-sm text-muted-foreground">No new notifications.</p>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
