export const getDashboardPath = (roles: string[]): string => {
  const adminRoles = ["Super Admin", "Admin"]
  const hrRoles = ["HR Manager"]
  const managerRoles = ["Department Manager"]
  const teamRoles = ["Team Leader"]
  const testerRoles = ["Tester"]
  const devRoles = ["Developer"]

  if (roles.some((r) => adminRoles.includes(r))) return "/dashboard/admin"
  if (roles.some((r) => hrRoles.includes(r))) return "/dashboard/hr"
  if (roles.some((r) => managerRoles.includes(r))) return "/dashboard/manager"
  if (roles.some((r) => teamRoles.includes(r))) return "/dashboard/team"
  if (roles.some((r) => testerRoles.includes(r))) return "/dashboard/tester"
  if (roles.some((r) => devRoles.includes(r))) return "/dashboard/developer"
  return "/dashboard/employee"
}
