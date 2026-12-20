import { vEmail } from "../validators";
import { useState } from "react";
import { Link } from "react-router-dom";
import api, { errorText } from "../api";
import AuthShell from "../components/AuthShell";
import { Alert, Button, Field } from "../components/ui";

export default function ForgotPassword() {
    const [email, setEmail] = useState("");
    const [error, setError] = useState("");
    const [sent, setSent] = useState(false);
    const [mailReady, setMailReady] = useState(true);
    const [loading, setLoading] = useState(false);

    const submit = async (e) => {
        e.preventDefault();
        setError("");
        if (vEmail(email)) return setError(vEmail(email));
        setLoading(true);
        try {
            const res = await api.post("/auth/forgot-password", { email: email.trim() });
            setMailReady(res.data.email_configured !== false);
            setSent(true);
        } catch (err) {
            setError(errorText(err));
        } finally {
            setLoading(false);
        }
    };

    return (
        <AuthShell title="Forgot password" subtitle="We will email you a link to set a new password."
            footer={<Link to="/login">Back to sign in</Link>}>
            {sent ? (
                mailReady
                    ? <Alert tone="green">If this email is registered, a reset link has been sent. Check your inbox (and spam folder). The link expires soon.</Alert>
                    : <Alert tone="amber">Email sending is not set up on this server yet, so no email was sent. Ask the administrator to set the email (SMTP) settings in System Settings, or to reset your password from the command line (reset_password.py).</Alert>
            ) : (
                <>
                    {error && <Alert>{error}</Alert>}
                    <form onSubmit={submit} noValidate>
                        <Field label="Email" name="email" type="email" autoComplete="email"
                            value={email} onChange={(e) => setEmail(e.target.value)} />
                        <Button type="submit" loading={loading}>Send reset link</Button>
                    </form>
                </>
            )}
        </AuthShell>
    );
}
