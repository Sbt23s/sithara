import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "./AuthContext";
import Layout from "../components/Layout";
import BrandLoader from "../components/BrandLoader";
import Forbidden from "../pages/Forbidden";

// Gate 1: you must be logged in. Shows the sidebar layout around the page.
export function Protected() {
    const { user, ready } = useAuth();
    if (!ready) return <div className="cg-fullscreen-loader"><BrandLoader size="xl" label="Verifying access..." /></div>;
    return user ? <Layout /> : <Navigate to="/login" replace />;
}

// Gate 2: you must have the right role (and permission, if given).
export function RequireAccess({ roles, permission }) {
    const { user, can } = useAuth();
    const roleOk = !roles || roles.includes(user.role);
    const permOk = !permission || can(permission);
    return roleOk && permOk ? <Outlet /> : <Forbidden />;
}