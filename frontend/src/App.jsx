import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { Protected, RequireAccess } from "./auth/Guards";
import { ToastProvider } from "./components/Toast";
import { homeFor } from "./menu";
import BrandLoader from "./components/BrandLoader";
import Login from "./pages/Login";
import Register from "./pages/Register";
import ForgotPassword from "./pages/ForgotPassword";
import ResetPassword from "./pages/ResetPassword";
import VerifyEmail from "./pages/VerifyEmail";
import Assistant from "./pages/Assistant";
import AdminChatbot from "./pages/AdminChatbot";
import AdminKnowledgeBase from "./pages/AdminKnowledgeBase";
import NotFound from "./pages/NotFound";
import Dashboard from "./pages/Dashboard";
import Family from "./pages/Family";
import Policies from "./pages/Policies";
import Payments from "./pages/Payments";
import Claims from "./pages/Claims";
import Insights from "./pages/Insights";
import Notifications from "./pages/Notifications";
import Profile from "./pages/Profile";
import AdminOverview from "./pages/AdminOverview";
import AdminClaims from "./pages/AdminClaims";
import AdminCompanies from "./pages/AdminCompanies";
import AdminUsers from "./pages/AdminUsers";
import AdminFamilies from "./pages/AdminFamilies";
import AdminPolicies from "./pages/AdminPolicies";
import AdminSettings from "./pages/AdminSettings";
import AdminMl from "./pages/AdminMl";
import AdminAudit from "./pages/AdminAudit";

// "/" sends you to the right place
function Home() {
  const { user, ready } = useAuth();
  if (!ready) return <div className="cg-fullscreen-loader"><BrandLoader size="xl" label="Loading ClaimGuard..." /></div>;
  return <Navigate to={user ? homeFor(user) : "/login"} replace />;
}

const STAFF = ["reviewer", "admin"];

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/forgot-password" element={<ForgotPassword />} />
            <Route path="/reset-password" element={<ResetPassword />} />
            <Route path="/verify-email" element={<VerifyEmail />} />

            {/* Gate 1: must be logged in */}
            <Route element={<Protected />}>
              {/* Everyone who is logged in */}
              <Route path="/notifications" element={<Notifications />} />
              <Route path="/profile" element={<Profile />} />
              <Route path="/assistant" element={<Assistant />} />

              {/* Customers only */}
              <Route element={<RequireAccess roles={["user"]} />}>
                <Route path="/dashboard" element={<Dashboard />} />
                <Route path="/family" element={<Family />} />
                <Route path="/policies" element={<Policies />} />
                <Route path="/payments" element={<Payments />} />
                <Route path="/claims" element={<Claims />} />
                <Route path="/insights" element={<Insights />} />
              </Route>

              {/* Staff: each page needs its own permission */}
              <Route element={<RequireAccess roles={STAFF} permission="reports:view" />}>
                <Route path="/admin" element={<AdminOverview />} />
              </Route>
              <Route element={<RequireAccess roles={STAFF} permission="claims:review" />}>
                <Route path="/admin/claims" element={<AdminClaims />} />
              </Route>
              <Route element={<RequireAccess roles={STAFF} permission="companies:manage" />}>
                <Route path="/admin/companies" element={<AdminCompanies />} />
              </Route>
              <Route element={<RequireAccess roles={STAFF} permission="users:manage" />}>
                <Route path="/admin/users" element={<AdminUsers />} />
              </Route>
              <Route element={<RequireAccess roles={STAFF} permission="data:manage" />}>
                <Route path="/admin/families" element={<AdminFamilies />} />
                <Route path="/admin/policies" element={<AdminPolicies />} />
              </Route>
              <Route element={<RequireAccess roles={STAFF} permission="settings:manage" />}>
                <Route path="/admin/settings" element={<AdminSettings />} />
                <Route path="/admin/ml" element={<AdminMl />} />
                <Route path="/admin/chatbot" element={<AdminChatbot />} />
                <Route path="/admin/knowledge" element={<AdminKnowledgeBase />} />
              </Route>
              <Route element={<RequireAccess roles={STAFF} permission="audit:view" />}>
                <Route path="/admin/audit" element={<AdminAudit />} />
              </Route>
            </Route>

            <Route path="*" element={<NotFound />} />
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  );
}
