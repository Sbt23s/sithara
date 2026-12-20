import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { homeFor } from "../menu";
import { Card, EmptyState } from "../components/ui";

export default function Forbidden() {
    const { user } = useAuth();
    return (
        <Card>
            <EmptyState title="Access denied (403)" text="Your role does not have permission to open this page." />
            <div style={{ textAlign: "center" }}><Link to={homeFor(user)}>Go to my home page</Link></div>
        </Card>
    );
}