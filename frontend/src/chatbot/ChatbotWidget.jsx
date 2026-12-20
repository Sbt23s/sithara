import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import Icon from "../components/Icon";
import ChatbotWorkspace from "./ChatbotWorkspace";
import "./chatbot.css";

export default function ChatbotWidget() {
  const [open, setOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    const onOpen = () => setOpen(true);
    const onKey = (e) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("chatbot:open", onOpen);
    document.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("chatbot:open", onOpen);
      document.removeEventListener("keydown", onKey);
    };
  }, []);

  // Hide floating widget on the dedicated full-page /assistant view
  if (location.pathname === "/assistant") return null;

  return (
    <>
      {!open && (
        <button
          type="button"
          className="cg-fab"
          onClick={() => setOpen(true)}
          aria-label="Open AI Assistant"
          title="Ask ClaimGuard AI (Text & Voice · EN / தமிழ்)"
        >
          <span className="cg-fab-orb">
            <Icon name="shield" size={20} />
          </span>
          <span className="cg-fab-text">
            <strong>AI Assistant</strong>
            <small>Voice · EN / தமிழ்</small>
          </span>
        </button>
      )}

      {open && (
        <div
          className="cg-drawer-backdrop"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setOpen(false);
          }}
        >
          <ChatbotWorkspace mode="drawer" onClose={() => setOpen(false)} />
        </div>
      )}
    </>
  );
}
