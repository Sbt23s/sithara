import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useSearchParams } from "react-router-dom";
import api, { errorText } from "../api";
import { useAuth } from "../auth/AuthContext";
import AuthShell from "../components/AuthShell";
import { Alert, Spinner } from "../components/ui";

export default function VerifyEmail() {
    const [params] = useSearchParams();
    const token = params.get("token") || "";
    const { user, updateUser } = useAuth();
    const [state, setState] = useState({ loading: true, error: "" });

    useEffect(() => {
        let alive = true;
        if (!token) { setState({ loading: false, error: "This verification link is incomplete." }); return; }
        api.post("/auth/verify-email", { token })
            .then(() => { if (alive) { setState({ loading: false, error: "" }); if (user) updateUser({ ...user, email_verified: true }); } })
            .catch((e) => alive && setState({ loading: false, error: errorText(e) }));
        return () => { alive = false; };
    }, [token]);

    return (
        <AuthShell title="Email verification" subtitle="" footer={<Link to={user ? "/" : "/login"}>Continue</Link>}>
            {state.loading ? <Spinner /> : state.error ? <Alert>{state.error}</Alert>
                : <Alert tone="green">Your email is verified. Thank you!</Alert>}
        </AuthShell>
    );
}
