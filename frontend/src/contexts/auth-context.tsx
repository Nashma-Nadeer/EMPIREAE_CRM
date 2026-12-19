"use client"

import React, {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
} from "react"
import { api, setAccessToken } from "@/lib/api"

interface Employee {
  id: number
  employee_id: string
  first_name: string
  last_name: string
  email: string
  roles: string[]
  mfa_enabled: boolean
  is_active: boolean
}

interface AuthContextType {
  user: Employee | null
  token: string | null
  isAuthenticated: boolean
  isLoading: boolean
  login: (accessToken: string, user: Employee) => void
  logout: () => void
  setAuth: (user: Employee | null, token: string | null) => void
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<Employee | null>(null)
  const [token, setToken] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    const initAuth = async () => {
      try {
        // Call /auth/me directly - browser will send HttpOnly cookies automatically
        const response = await api.get("/auth/me")
        setUser(response.data)
        // We can't read HttpOnly cookie, but we know we're authenticated if /auth/me succeeds
        setToken("authenticated") // placeholder to indicate authenticated state
      } catch {
        setToken(null)
        setUser(null)
      } finally {
        setIsLoading(false)
      }
    }
    initAuth()
  }, [])

  const login = useCallback((accessToken: string, userData: Employee) => {
    setToken(accessToken)
    setAccessToken(accessToken)
    setUser(userData)
  }, [])

  const logout = useCallback(() => {
    setToken(null)
    setAccessToken(null)
    setUser(null)
    document.cookie = "access_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT"
    document.cookie = "refresh_token=; path=/auth/refresh; expires=Thu, 01 Jan 1970 00:00:00 GMT"
    document.cookie = "csrf_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT"
    window.location.href = "/login"
  }, [])

  const setAuth = useCallback((userData: Employee | null, authToken: string | null) => {
    setUser(userData)
    setToken(authToken)
  }, [])

  return (
    <AuthContext.Provider value={{ user, token, isAuthenticated: !!user, isLoading, login, logout, setAuth }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider")
  }
  return context
}
