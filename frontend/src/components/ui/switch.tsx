"use client"

import * as React from "react"
import { cn } from "@/lib/utils"

const Switch = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, checked, ...props }, ref) => (
  <input
    type="checkbox"
    ref={ref as React.Ref<HTMLInputElement>}
    checked={checked}
    className={cn(
      "peer shrink-0 rounded-full border border-input bg-transparent focus:outline-none focus:ring-0",
      className
    )}
    {...props}
  />
))
Switch.displayName = "Switch"

const SwitchThumb = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    className={cn(
      "pointer-events-none block rounded-full w-5 h-5 transition-colors duration-300 ease-in-out bg-background ring-0 transition-transform",
      className
    )}
    {...props}
  />
))
SwitchThumb.displayName = "SwitchThumb"

const SwitchTrack = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    className={cn(
      "h-[0.175rem] w-6 shrink-0 rounded-full border border-input bg-secondary duration-200",
      className
    )}
    {...props}
  />
))
SwitchTrack.displayName = "SwitchTrack"

export { Switch, SwitchThumb, SwitchTrack }
