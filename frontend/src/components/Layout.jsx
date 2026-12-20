import { useState } from "react";
import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";
import Topbar from "./Topbar";
import VerifyBanner from "./VerifyBanner";
import ChatbotWidget from "../chatbot/ChatbotWidget";

export default function Layout() {
    const [open, setOpen] = useState(false); // sidebar open/closed on phones
    return (
        <div className="shell">
            <Sidebar open={open} onClose={() => setOpen(false)} />
            <div className="main">
                <Topbar onMenu={() => setOpen(true)} />
                <main className="content">
                    <VerifyBanner />
                    <Outlet />
                </main>
            </div>
            <ChatbotWidget />
        </div>
    );
}