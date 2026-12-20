import { useState } from "react";
import api, { errorText } from "../api";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "./ui";
import { useToast } from "./Toast";

// Shown to customers whose email is not verified yet
export default function VerifyBanner() {
    const { user } = useAuth();
    const toast = useToast();
    const [busy, setBusy] = useState(false);
    if (!user || user.email_verified) return null;
    const resend = async () => {
        setBusy(true);
        try { await api.post("/auth/resend-verification"); toast.success("Verification email sent."); }
        catch (e) { toast.error(errorText(e)); }
        finally { setBusy(false); }
    };
    return (
        <Alert tone="amber">
            Please verify your email address ({user.email}). Check your inbox for the link.{" "}
            <button type="button" className="link-btn" onClick={resend} disabled={busy}>Resend email</button>
        </Alert>
    );
}
