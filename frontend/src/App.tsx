import React from "react"
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom"
import { AuthProvider, useAuth } from "@/contexts/auth-context"
import { Sidebar } from "@/components/layout/sidebar"
import { TopBar } from "@/components/layout/topbar"

// Lazy load pages
const Login = React.lazy(() => import("@/pages/Login"))
const ForgotPassword = React.lazy(() => import("@/pages/ForgotPassword"))
const ResetPassword = React.lazy(() => import("@/pages/ResetPassword"))
const EmployeeDashboard = React.lazy(() => import("@/pages/EmployeeDashboard"))
const AdminDashboard = React.lazy(() => import("@/pages/AdminDashboard"))
const EmployeeDirectory = React.lazy(() => import("@/pages/EmployeeDirectory"))
const EmployeeProfile = React.lazy(() => import("@/pages/EmployeeProfile"))
const EmployeeCreate = React.lazy(() => import("@/pages/EmployeeCreate"))
const EmployeeEdit = React.lazy(() => import("@/pages/EmployeeEdit"))
const RolePermissionMgmt = React.lazy(() => import("@/pages/RolePermissionMgmt"))
const AttendancePage = React.lazy(() => import("@/pages/AttendancePage"))
const FaceRegistration = React.lazy(() => import("@/pages/FaceRegistration"))

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth()

  if (isLoading) {
    return null
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  return <>{children}</>
}

function AuthRoute({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth()

  if (isLoading) {
    return null
  }

  if (user) {
    return <Navigate to={getDashboardPath(user.roles || [])} replace />
  }

  return <>{children}</>
}
import { Outlet } from "react-router-dom"
import { getDashboardPath } from "@/lib/dashboard-routes"

function Layout() {
  return (
    <div className="min-h-screen bg-background">
      <Sidebar />
      <div className="flex flex-col">
        <TopBar />
        <main className="flex-1 pl-64 md:pl-64 p-4 pt-14">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

function FallbackRedirect() {
  const { user } = useAuth()
  return <Navigate to={user ? getDashboardPath(user.roles || []) : "/login"} replace />
}

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Auth routes */}
          <Route path="/login" element={<AuthRoute><Login /></AuthRoute>} />
          <Route path="/forgot-password" element={<AuthRoute><ForgotPassword /></AuthRoute>} />
          <Route path="/reset-password" element={<AuthRoute><ResetPassword /></AuthRoute>} />

          {/* Protected app routes */}
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <Layout />
              </ProtectedRoute>
            }
          >
            <Route index element={<FallbackRedirect />} />
            <Route path="dashboard/employee" element={<EmployeeDashboard />} />
            <Route path="dashboard/admin" element={<AdminDashboard />} />
            <Route path="employees" element={<EmployeeDirectory />} />
            <Route path="employees/create" element={<EmployeeCreate />} />
            <Route path="employees/:id" element={<EmployeeProfile />} />
            <Route path="employees/:id/edit" element={<EmployeeEdit />} />
            <Route path="roles" element={<RolePermissionMgmt />} />
            <Route path="attendance" element={<AttendancePage />} />
            <Route path="faces/register" element={<FaceRegistration />} />
          </Route>

          <Route path="*" element={<FallbackRedirect />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}

export default App
