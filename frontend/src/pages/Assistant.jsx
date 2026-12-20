import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { PageHeader } from "../components/ui";
import ChatbotWorkspace from "../chatbot/ChatbotWorkspace";

export default function Assistant() {
  const { user } = useAuth();
  return (
    <>
      <PageHeader
        title="AI Assistant"
        subtitle="Voice-enabled, role-based bilingual assistant (English & தமிழ்) backed by real-time data and Knowledge Base RAG."
        actions={
          user?.role === "admin" && (
            <>
              <Link className="btn btn-secondary" to="/admin/knowledge">Knowledge Base</Link>
              <Link className="btn btn-secondary" to="/admin/chatbot">AI Configuration</Link>
            </>
          )
        }
      />
      <ChatbotWorkspace mode="full" />
    </>
  );
}
