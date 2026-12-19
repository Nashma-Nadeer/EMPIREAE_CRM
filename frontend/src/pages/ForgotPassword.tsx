"use client"

import React, { useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Mail, AlertCircle, CheckCircle } from "lucide-react"
import { cn } from "@/lib/utils"
import { api } from "@/lib/api"

export default function ForgotPassword() {
  const [step, setStep] = useState<"request" | "success">("request")
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  const onSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const formData = new FormData(e.currentTarget)
    const email = formData.get("email") as string

    setLoading(true)
    setError(null)
    try {
      const response = await api.post("/auth/forgot-password", { email })
      if (response.data.reset_token) {
        // Dev mode: show token directly
        setStep("success")
      } else {
        setStep("success")
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || "Request failed. Please try again.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4">
      <Card className="w-full md:w-[450px] shadow-xl">
        <CardHeader className="text-center space-y-1">
          <CardTitle className="text-2xl font-bold text-primary">Empireae CRM</CardTitle>
          <CardDescription>
            {step === "request" ? "Reset your password" : "Reset link sent"}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {step === "request" && (
            <>
              {error && (
                <div className="rounded-md bg-destructive/10 p-3 border border-destructive/20 text-sm text-destructive">
                  <AlertCircle className="h-4 w-4 inline mr-2" /> {error}
                </div>
              )}
              <form onSubmit={onSubmit} className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="email">Email</Label>
                  <Input
                    id="email"
                    type="email"
                    placeholder="name@company.com"
                    required
                  />
                </div>
                <Button type="submit" className="w-full bg-primary text-primary-foreground hover:bg-primary/90 disabled:opacity-70" disabled={loading}>
                  {loading ? "Sending..." : "Send reset link"}
                </Button>
              </form>
              <p className="text-center text-sm text-muted-foreground">
                Remember your password?{" "}
                <Link to="/login" className="text-primary hover:underline">
                  Sign in
                </Link>
              </p>
            </>
          )}
          {step === "success" && (
            <div className="text-center space-y-4">
              <div className="flex items-center justify-center">
                <CheckCircle className="h-12 w-12 text-green-500" />
              </div>
              <h3 className="text-lg font-medium">Check your email</h3>
              <p className="text-sm text-muted-foreground">
                We've sent a password reset link to your email address.
              </p>
              <Button onClick={() => navigate("/login")} className="w-full bg-primary text-primary-foreground hover:bg-primary/90">
                Back to sign in
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
