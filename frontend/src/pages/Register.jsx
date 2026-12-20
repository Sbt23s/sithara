import { vEmail, vMobile, vName, vPassword } from "../validators";
import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { errorText } from "../api";
import { homeFor } from "../menu";
import AuthShell from "../components/AuthShell";
import BrandLoader from "../components/BrandLoader";
import { Alert, Button, Field } from "../components/ui";

// Same rules as the backend, checked here first so the user gets instant feedback
function validate(f) {
    const e = {};
    e.full_name = vName(f.full_name);
    e.email = vEmail(f.email);
    e.mobile = vMobile(f.mobile);
    e.password = vPassword(f.password);
    if (!f.confirm) e.confirm = "Re-enter your password.";
    else if (f.confirm !== f.password) e.confirm = "Passwords do not match.";
    Object.keys(e).forEach((k) => { if (!e[k]) delete e[k]; });
    return e;
}

export default function Register() {
    const { user, ready, register } = useAuth();
    const navigate = useNavigate();
    const [form, setForm] = useState({ full_name: "", email: "", mobile: "", password: "", confirm: "" });
    const [errors, setErrors] = useState({});
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    if (!ready) return <div className="cg-fullscreen-loader"><BrandLoader size="xl" label="Loading ClaimGuard..." /></div>;
    if (user) return <Navigate to={homeFor(user)} replace />;

    const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });

    const submit = async (e) => {
        e.preventDefault();
        setError("");
        const found = validate(form);
        setErrors(found);
        if (Object.keys(found).length) return;
        setLoading(true);
        try {
            await register({
                full_name: form.full_name.trim(), email: form.email.trim(),
                mobile: form.mobile, password: form.password,
            });
            navigate("/login", { replace: true, state: { registered: true } });
        } catch (err) {
            setError(errorText(err));
        } finally {
            setLoading(false);
        }
    };

    return (
        <AuthShell title="Create your account" subtitle="Manage your policies and claims in one place."
            footer={<>Already registered? <Link to="/login">Sign in</Link></>}>
            {error && <Alert>{error}</Alert>}
            <form onSubmit={submit} noValidate>
                <Field label="Full name" name="full_name" autoComplete="name" maxLength={100} value={form.full_name}
                    onChange={change} error={errors.full_name} />
                <Field label="Email" name="email" type="email" autoComplete="email" maxLength={150} value={form.email}
                    onChange={change} error={errors.email} />
                <Field label="Mobile number" name="mobile" digitsOnly maxLength={10} value={form.mobile}
                    onChange={change} error={errors.mobile} hint="10 digits, starting with 6, 7, 8 or 9" />
                <Field label="Password" name="password" type="password" autoComplete="new-password"
                    maxLength={72} value={form.password} onChange={change} error={errors.password}
                    hint="At least 8 characters, with letters and numbers" />
                <Field label="Confirm password" name="confirm" type="password" autoComplete="new-password"
                    value={form.confirm} onChange={change} error={errors.confirm} />
                <Button type="submit" loading={loading}>Create account</Button>
            </form>
        </AuthShell>
    );
}