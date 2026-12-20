import { useEffect, useState } from "react";
import api from "../api";
import Icon from "./Icon";

const DEFAULTS = {
    headline: "Smarter insurance claims. Safer families.",
    tagline: "Manage every family policy in one place and let AI flag risky claims before they cost you money.",
};
const FEATURES = [
    ["shield", "All policies in one place", "Life, Health, Vehicle and Property for the whole family."],
    ["file", "AI fraud risk analysis", "Every claim is scored 0-100 with clear reasons for the reviewer."],
    ["bell", "Never miss a renewal", "Expiry and premium reminders by notification and email."],
];

// Split layout used by Login, Register and the password pages:
// left = product hero (image and text are configured by the admin), right = the form card.
export default function AuthShell({ title, subtitle, children, footer }) {
    const [brand, setBrand] = useState(DEFAULTS);
    const [hero, setHero] = useState("/login-hero.png");

    useEffect(() => {
        let alive = true;
        api.get("/public/branding").then((r) => {
            if (!alive) return;
            setBrand({ headline: r.data.headline || DEFAULTS.headline, tagline: r.data.tagline || DEFAULTS.tagline });
            if (r.data.custom_hero) setHero(`${import.meta.env.VITE_API_URL}/public/hero-image?v=${encodeURIComponent(r.data.hero_version || "")}`);
        }).catch(() => {});                       // if the server is unreachable the default hero is used
        return () => { alive = false; };
    }, []);

    return (
        <div className="auth-split">
            <aside className="auth-hero" style={{ backgroundImage: `url("${hero}")` }}>
                <div className="auth-hero-shade" />
                <div className="auth-hero-content">
                    <div className="auth-hero-brand">
                        <span className="brand-mark"><Icon name="shield" size={22} /></span>
                        <span>ClaimGuard</span>
                    </div>
                    <div>
                        <h2>{brand.headline}</h2>
                        <p className="auth-hero-text">{brand.tagline}</p>
                        <ul className="auth-hero-list">
                            {FEATURES.map(([icon, head, text]) => (
                                <li key={head}>
                                    <span className="auth-hero-icon"><Icon name={icon} size={18} /></span>
                                    <span><strong>{head}</strong><br /><span>{text}</span></span>
                                </li>
                            ))}
                        </ul>
                    </div>
                    <div className="auth-hero-foot">Human-reviewed decisions · Secure by design · Built for families</div>
                </div>
            </aside>

            <main className="auth-side">
                <div className="card auth-card">
                    <div className="auth-brand">
                        <span className="brand-mark"><Icon name="shield" size={22} /></span>
                        <span>ClaimGuard</span>
                    </div>
                    <h1>{title}</h1>
                    <p className="muted">{subtitle}</p>
                    <div className="auth-body">{children}</div>
                    <div className="auth-footer">{footer}</div>
                </div>
            </main>
        </div>
    );
}
