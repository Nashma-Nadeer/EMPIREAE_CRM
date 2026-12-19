import axios, { AxiosError, InternalAxiosRequestConfig } from "axios"

const API_BASE_URL = ""

export const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
})

// In-memory access token (kept in memory only; the backend also sets an
// HttpOnly access_token cookie which the backend accepts as a fallback).
let memoryAccessToken: string | null = null

export function setAccessToken(token: string | null) {
  memoryAccessToken = token
}

let isRefreshing = false
let refreshSubscribers: ((token: string) => void)[] = []

const onRefreshed = (token: string) => {
  refreshSubscribers.forEach((callback) => callback(token))
  refreshSubscribers = []
}

const addRefreshSubscriber = (callback: (token: string) => void) => {
  refreshSubscribers.push(callback)
}

// Request interceptor: add access token from in-memory storage or cookie.
api.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const accessToken = memoryAccessToken || getCookie("access_token")
    if (accessToken) {
      config.headers.Authorization = `Bearer ${accessToken}`
    }
    return config
  },
  (error) => Promise.reject(error)
)

// Response interceptor: handle 401 with refresh token rotation
api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean }

    // Skip auto-refresh/redirect for auth endpoints that are called before session is established
    if (originalRequest.url === "/auth/me" || originalRequest.url === "/auth/sessions") {
      return Promise.reject(error)
    }

    if (error.response?.status === 401 && !originalRequest._retry) {
      if (!isRefreshing) {
        isRefreshing = true
        try {
          const response = await axios.post(
            `${API_BASE_URL}/auth/refresh`,
            {},
            { withCredentials: true }
          )
          const { access_token } = response.data
          setAccessToken(access_token)
          onRefreshed(access_token)
          isRefreshing = false
        } catch (refreshError) {
          isRefreshing = false
          // Refresh failed, redirect to login
          document.cookie = "access_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT"
          document.cookie = "refresh_token=; path=/auth/refresh; expires=Thu, 01 Jan 1970 00:00:00 GMT"
          document.cookie = "csrf_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT"
          window.location.href = "/login"
          return Promise.reject(refreshError)
        }
      }

      return new Promise((resolve) => {
        addRefreshSubscriber((token: string) => {
          originalRequest.headers.Authorization = `Bearer ${token}`
          originalRequest._retry = true
          resolve(api(originalRequest))
        })
      })
    }

    return Promise.reject(error)
  }
)

function getCookie(name: string): string | null {
  const value = `; ${document.cookie}`
  const parts = value.split(`; ${name}=`)
  if (parts.length === 2) {
    return parts.pop()?.split(";").shift() || null
  }
  return null
}

export default api
