import { vEmail } from "../validators";
import { useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { errorText } from "../api";
import { homeFor } from "../menu";
import AuthShell from "../components/AuthShell";
import BrandLoader from "../components/BrandLoader";
import { Alert, Button, Field } from "../components/ui";

// Demo accounts: hard-coded for development only. In production the list comes from /demo-accounts.json, a file the site owner writes on the server (nothing secret is stored in the code).
const DEMO_ACCOUNTS = [
    { label: "Customer", email: "ravi@test.com", password: "Test@1234" },
    { label: "Reviewer", email: "reviewer@claimguard.com", password: "review12345" },
    { label: "Admin", email: "admin@claimguard.com", password: "admin12345" },
];

export default function Login() {
    const [demoList, setDemoList] = useState(import.meta.env.DEV ? DEMO_ACCOUNTS : []);
    useEffect(() => {
        if (import.meta.env.DEV) return;
        fetch("/demo-accounts.json", { cache: "no-store" }).then((r) => (r.ok ? r.json() : [])).then((d) => {
            if (Array.isArray(d)) setDemoList(d.filter((a) => a && a.email && a.password).slice(0, 5).map((a) => ({ label: String(a.label || "Account"), email: String(a.email), password: String(a.password) })));
        }).catch(() => {});
    }, []);
    const { user, ready, login } = useAuth();
    const navigate = useNavigate();
    const location = useLocation();
    const [form, setForm] = useState({ email: "", password: "" });
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    if (!ready) return <div className="cg-fullscreen-loader"><BrandLoader size="xl" label="Loading ClaimGuard..." /></div>;
    if (user) return <Navigate to={homeFor(user)} replace />;

    const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });

    const submit = async (e) => {
        e.preventDefault();
        setError("");
        if (!form.email.trim()) return setError("Enter your email address.");
        if (vEmail(form.email)) return setError(vEmail(form.email));
        if (!form.password) return setError("Enter your password.");
        setLoading(true);
        try {
            const u = await login(form.email.trim(), form.password);
            navigate(homeFor(u), { replace: true });
        } catch (err) {
            setError(errorText(err));
        } finally {
            setLoading(false);
        }
    };

    return (
        <AuthShell title="Sign in" subtitle="Welcome back. Enter your details to continue."
            footer={<>New here? <Link to="/register">Create an account</Link></>}>
            {location.state?.reset && <Alert tone="green">Password changed. Please sign in with your new password.</Alert>}
            {location.state?.registered && <Alert tone="green">Account created. Please sign in.</Alert>}
            {error && <Alert>{error}</Alert>}
            <form onSubmit={submit} noValidate>
                <Field label="Email" name="email" type="email" autoComplete="email"
                    value={form.email} onChange={change} />
                <Field label="Password" name="password" type="password" autoComplete="current-password"
                    value={form.password} onChange={change} />
                <div style={{ textAlign: "right", margin: "-4px 0 10px" }}><Link to="/forgot-password">Forgot password?</Link></div>
                <Button type="submit" loading={loading}>Sign in</Button>
            </form>

            {/* Demo helper: always shown in development; in production only if the owner placed /demo-accounts.json on the server */}
            {demoList.length > 0 && (
                <div className="demo-box">
                    <div className="demo-title">Demo accounts (click to fill)</div>
                    {demoList.map((a) => (
                        <button type="button" key={a.email} className="demo-row"
                            onClick={() => { setError(""); setForm({ email: a.email, password: a.password }); }}>
                            <span><strong>{a.label}</strong><br />{a.email}</span>
                            <span className="muted">{a.password}</span>
                        </button>
                    ))}
                </div>
            )}
        </AuthShell>
    );
}