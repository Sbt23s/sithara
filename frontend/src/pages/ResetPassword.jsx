import { vPassword } from "../validators";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api, { errorText } from "../api";
import AuthShell from "../components/AuthShell";
import { Alert, Button, Field } from "../components/ui";

export default function ResetPassword() {
    const [params] = useSearchParams();
    const token = params.get("token") || "";
    const navigate = useNavigate();
    const [form, setForm] = useState({ password: "", confirm: "" });
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    const submit = async (e) => {
        e.preventDefault();
        setError("");
        if (vPassword(form.password, "New password")) return setError(vPassword(form.password, "New password"));
        if (form.password !== form.confirm) return setError("Passwords do not match.");
        setLoading(true);
        try {
            await api.post("/auth/reset-password", { token, new_password: form.password });
            navigate("/login", { replace: true, state: { reset: true } });
        } catch (err) {
            setError(errorText(err));
        } finally {
            setLoading(false);
        }
    };

    if (!token) return (
        <AuthShell title="Reset password" subtitle="" footer={<Link to="/forgot-password">Request a new link</Link>}>
            <Alert>This reset link is incomplete. Request a new one.</Alert>
        </AuthShell>
    );

    return (
        <AuthShell title="Set a new password" subtitle="Choose a strong password you have not used before."
            footer={<Link to="/login">Back to sign in</Link>}>
            {error && <Alert>{error}</Alert>}
            <form onSubmit={submit} noValidate>
                <Field label="New password" name="password" type="password" autoComplete="new-password"
                    value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
                <Field label="Confirm new password" name="confirm" type="password" autoComplete="new-password"
                    value={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.value })} />
                <Button type="submit" loading={loading}>Reset password</Button>
            </form>
        </AuthShell>
    );
}
