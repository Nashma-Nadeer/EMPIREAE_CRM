"use client"

import * as React from "react"
import { Link, useLocation } from "react-router-dom"
import { Menu, LayoutDashboard, Users, Shield, Calendar, BarChart3, Settings, LogOut, Fingerprint } from "lucide-react"
import { cn } from "@/lib/utils"
import { useAuth } from "@/contexts/auth-context"
import { getDashboardPath } from "@/lib/dashboard-routes"

const navItems = [
  { name: "Dashboard", href: "dashboard", icon: LayoutDashboard, key: "dashboard" },
  { name: "Employees", href: "/employees", icon: Users },
  { name: "Attendance", href: "/attendance", icon: Calendar },
  { name: "Face Registration", href: "/faces/register", icon: Fingerprint },
  { name: "Roles & Permissions", href: "/roles", icon: Shield },
  { name: "Reports", href: "/reports", icon: BarChart3 },
]

export function Sidebar({ className }: { className?: string }) {
  const [collapsed, setCollapsed] = React.useState(false)
  const { user } = useAuth()
  const location = useLocation()

  const dashboardHref = getDashboardPath(user?.roles || [])
  const items = navItems.map((item) =>
    item.key === "dashboard" ? { ...item, href: dashboardHref } : item
  )

  return (
    <aside
      className={cn(
        "fixed inset-0 z-50 flex flex-col border-r border-border bg-background transition-all duration-300",
        collapsed ? "w-16" : "w-64",
        className
      )}
    >
      <div className="flex items-center justify-between h-12 px-4 border-b border-border">
        <div className="flex items-center gap-2">
          <div className="h-8 w-8 rounded-xl bg-primary text-primary-foreground flex items-center justify-center">
            <span className="text-lg font-bold">E</span>
          </div>
          {!collapsed && <span className="font-bold text-xl tracking-tight text-primary">Empireae</span>}
        </div>
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="p-2 text-muted-foreground hover:text-primary transition-colors"
          aria-label="Toggle sidebar"
        >
          <Menu className={cn(collapsed ? "" : "hidden", "h-5 w-5")} />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto p-3 space-y-1">
        {items.map((item) => {
          const Icon = item.icon
          const isActive = location.pathname === item.href || location.pathname.startsWith(item.href + "/")
          return (
            <Link
              key={item.name}
              to={item.href}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                isActive
                  ? "bg-accent text-accent-foreground"
                  : "text-muted-foreground hover:bg-accent hover:text-accent-foreground",
              )}
            >
              <Icon className="h-5 w-5" />
              {!collapsed && item.name}
            </Link>
          )
        })}
      </nav>

      <div className="p-3 border-t border-border">
        <button
          className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-accent hover:text-destructive transition-colors"
          onClick={() => {}}
        >
          <LogOut className="h-5 w-5" />
          {!collapsed && "Sign out"}
        </button>
      </div>
    </aside>
  )
}
