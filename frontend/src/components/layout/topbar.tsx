"use client"

import * as React from "react"
import { Search, Bell, HelpCircle } from "lucide-react"
import { ThemeToggle } from "@/components/layout/theme-toggle"
import { cn } from "@/lib/utils"
import { useAuth } from "@/contexts/auth-context"

export function TopBar({ className }: { className?: string }) {
  const { user } = useAuth()

  return (
    <header
      className={cn(
        "fixed inset-x-0 top-0 z-40 h-14 border-b border-border bg-background flex items-center justify-between px-4",
        className
      )}
    >
      <div className="flex items-center gap-4">
        <div className="relative hidden md:block">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <input
            type="search"
            placeholder="Search..."
            className="h-9 pl-10 pr-3 rounded-md border border-input bg-background text-sm outline-none focus:ring-1 focus:ring-ring"
          />
        </div>
      </div>

      <div className="flex items-center gap-3">
        <button className="p-2 text-muted-foreground hover:text-primary transition-colors" aria-label="Notifications">
          <Bell className="h-5 w-5" />
          <span className="absolute top-1 right-1 h-1.5 w-1.5 rounded-full bg-destructive" />
        </button>
        <button className="p-2 text-muted-foreground hover:text-primary transition-colors" aria-label="Help">
          <HelpCircle className="h-5 w-5" />
        </button>
        <ThemeToggle />
        <div className="flex items-center gap-2 pl-4 border-l border-border">
          <div className="hidden md:block text-right">
            <p className="text-sm font-medium">{user ? `${user.first_name} ${user.last_name}` : "Guest"}</p>
            <p className="text-xs text-muted-foreground">{user ? user.email : ""}</p>
          </div>
          {user ? (
            <div className="h-8 w-8 rounded-full bg-primary text-primary-foreground flex items-center justify-center text-sm font-medium">
              {`${user.first_name.charAt(0)}${user.last_name.charAt(0)}`}
            </div>
          ) : (
            <div className="h-8 w-8 rounded-full bg-primary text-primary-foreground flex items-center justify-center text-sm font-medium">
              GD
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
