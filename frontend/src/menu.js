// One list drives the whole sidebar. A link shows only if the user's
// role is listed in `roles` AND (if present) they hold the `permission`.
const ALL = ["user", "reviewer", "admin"];

export const MENU = [
  {
    section: "My Insurance",
    items: [
      { label: "Dashboard", to: "/dashboard", icon: "home", roles: ["user"] },
      { label: "Family Members", to: "/family", icon: "users", roles: ["user"] },
      { label: "My Policies", to: "/policies", icon: "shield", roles: ["user"] },
      { label: "Premium Payments", to: "/payments", icon: "list", roles: ["user"] },
      { label: "My Claims", to: "/claims", icon: "file", roles: ["user"] },
      { label: "AI Insights", to: "/insights", icon: "chart", roles: ["user"] },
    ],
  },
  {
    section: "Administration",
    items: [
      { label: "Overview", to: "/admin", icon: "chart", roles: ["reviewer", "admin"], permission: "reports:view" },
      { label: "Claims Review", to: "/admin/claims", icon: "file", roles: ["reviewer", "admin"], permission: "claims:review" },
      { label: "Families", to: "/admin/families", icon: "users", roles: ["admin"], permission: "data:manage" },
      { label: "All Policies", to: "/admin/policies", icon: "shield", roles: ["admin"], permission: "data:manage" },
      { label: "Companies", to: "/admin/companies", icon: "building", roles: ["admin"], permission: "companies:manage" },
      { label: "Users & Roles", to: "/admin/users", icon: "users", roles: ["admin"], permission: "users:manage" },
      { label: "ML Model", to: "/admin/ml", icon: "chart", roles: ["admin"], permission: "settings:manage" },
      { label: "System Settings", to: "/admin/settings", icon: "list", roles: ["admin"], permission: "settings:manage" },
      { label: "Audit Log", to: "/admin/audit", icon: "list", roles: ["admin"], permission: "audit:view" },
    ],
  },
  {
    section: "Account",
    items: [
      { label: "Notifications", to: "/notifications", icon: "bell", roles: ALL },
      { label: "My Profile", to: "/profile", icon: "user", roles: ALL },
    ],
  },
];

export function menuFor(user) {
  if (!user) return [];
  const perms = user.permissions || [];
  return MENU.map((g) => ({
    ...g,
    items: g.items.filter(
      (i) => i.roles.includes(user.role) && (!i.permission || perms.includes(i.permission))
    ),
  })).filter((g) => g.items.length > 0);
}

// Where each role lands after login
export const homeFor = (user) => (user && user.role !== "user" ? "/admin" : "/dashboard");
