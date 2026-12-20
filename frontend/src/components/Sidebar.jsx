import { NavLink } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { menuFor } from "../menu";
import Icon from "./Icon";

export default function Sidebar({ open, onClose }) {
    const { user } = useAuth();
    return (
        <>
            <div className={`overlay ${open ? "show" : ""}`} onClick={onClose} />
            <aside className={`sidebar ${open ? "open" : ""}`}>
                <div className="brand">
                    <span className="brand-mark"><Icon name="shield" size={20} /></span>
                    <span>ClaimGuard</span>
                </div>
                <nav>
                    {menuFor(user).map((group) => (
                        <div key={group.section}>
                            <div className="nav-section">{group.section}</div>
                            {group.items.map((item) => (
                                <NavLink key={item.to} to={item.to} end={item.to === "/admin"}
                                    className={({ isActive }) => "nav-link" + (isActive ? " active" : "")}
                                    onClick={onClose}>
                                    <Icon name={item.icon} />
                                    {item.label}
                                </NavLink>
                            ))}
                        </div>
                    ))}
                </nav>
                {user?.role === "admin" && (user.permissions || []).includes("settings:manage") && <div style={{ marginTop: 14, borderTop: "1px solid rgba(255,255,255,.1)", paddingTop: 10 }}>
                    <div className="nav-section">AI Chatbot</div>
                    {user?.role === "admin" && (user.permissions || []).includes("settings:manage") && (
                        <>
                            <NavLink to="/admin/chatbot" className="cg-sidebar-sublink" onClick={onClose}>
                                <Icon name="list" size={16} />
                                <span>AI Chatbot Config</span>
                            </NavLink>
                            <NavLink to="/admin/knowledge" className="cg-sidebar-sublink" onClick={onClose}>
                                <Icon name="file" size={16} />
                                <span>Knowledge Base (RAG)</span>
                            </NavLink>
                        </>
                    )}
                </div>}
            </aside>
        </>
    );
}