import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import api from "../api";
import { useAuth } from "../auth/AuthContext";
import { ROLE_TONE } from "../labels";
import { Badge } from "./ui";
import Icon from "./Icon";
import { useToast } from "./Toast";

export default function Topbar({ onMenu }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();
  const [unread, setUnread] = useState(0);

  // The bell number: refresh on every page change, every minute, and when a page says "notifications changed"
  const prev = useRef(null);
  const refresh = useCallback(() => {
    api.get("/notifications/unread-count").then((r) => {
      const n = r.data.unread;
      if (prev.current !== null && n > prev.current) toast.success(n - prev.current === 1 ? "You have a new notification" : `You have ${n - prev.current} new notifications`);
      prev.current = n;
      setUnread(n);
    }).catch(() => {});
  }, [toast]);
  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 15000);             // near real-time: every 15 seconds
    const onVisible = () => { if (document.visibilityState === "visible") refresh(); };
    window.addEventListener("notifications:changed", refresh);
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", onVisible);
    return () => { clearInterval(timer); window.removeEventListener("notifications:changed", refresh); window.removeEventListener("focus", refresh); document.removeEventListener("visibilitychange", onVisible); };
  }, [refresh, location.pathname]);

  return (
    <header className="topbar">
      <button className="icon-btn menu-btn" onClick={onMenu} aria-label="Open menu">
        <Icon name="menu" size={22} />
      </button>
      <div className="spacer" />

      <Link to="/notifications" className="icon-btn bell" title="Notifications" aria-label={`Notifications, ${unread} unread`}>
        <Icon name="bell" size={20} />
        {unread > 0 && <span className="dot">{unread > 9 ? "9+" : unread}</span>}
      </Link>

      <Link to="/profile" className="user-chip" title="My profile">
        <div className="avatar">{user.full_name.charAt(0).toUpperCase()}</div>
        <div className="user-meta">
          <strong>{user.full_name}</strong>
          <Badge tone={ROLE_TONE[user.role]}>{user.role}</Badge>
        </div>
      </Link>
      <button className="icon-btn" title="Sign out" onClick={() => { logout(); navigate("/login"); }}>
        <Icon name="logout" />
      </button>
    </header>
  );
}
