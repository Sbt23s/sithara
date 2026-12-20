import { useId } from "react";
import Icon from "./Icon";
import "../chatbot/chatbot.css";

/**
 * Premium lightweight loading animation centered around the existing ClaimGuard company logo
 * (or admin-configured custom logo) with dual subtle rotating circular rings, smooth pulse, and soft glow.
 */
export default function BrandLoader({ size = "md", label = "", logoUrl = null, inline = false }) {
  const gradId = useId();
  const innerGradId = useId();
  const iconSize =
    size === "xs" ? 13 : size === "sm" ? 16 : size === "lg" ? 28 : size === "xl" ? 34 : 22;
  const ringPx =
    size === "xs" ? 32 : size === "sm" ? 44 : size === "lg" ? 92 : size === "xl" ? 132 : 64;

  return (
    <div
      className={`cg-loader cg-loader-${size}${inline ? " cg-loader-inline" : ""}`}
      role="status"
      aria-live="polite"
      aria-label={label || "Loading"}
    >
      <div className="cg-loader-stage">
        <span className="cg-loader-glow" aria-hidden="true" />
        <svg
          className="cg-loader-ring"
          width={ringPx}
          height={ringPx}
          viewBox="0 0 64 64"
          aria-hidden="true"
        >
          <defs>
            <linearGradient id={gradId} x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#1d4ed8" />
              <stop offset="55%" stopColor="#60a5fa" />
              <stop offset="100%" stopColor="#f59e0b" />
            </linearGradient>
          </defs>
          <circle
            cx="32"
            cy="32"
            r="28.5"
            fill="none"
            stroke="rgba(29, 78, 216, 0.14)"
            strokeWidth="2.2"
          />
          <circle
            cx="32"
            cy="32"
            r="28.5"
            fill="none"
            stroke={`url(#${gradId})`}
            strokeWidth="2.6"
            strokeLinecap="round"
            strokeDasharray="112 68"
          />
        </svg>

        {(size === "lg" || size === "xl") && (
          <svg
            className="cg-loader-ring-inner"
            width={Math.round(ringPx * 0.8)}
            height={Math.round(ringPx * 0.8)}
            viewBox="0 0 64 64"
            aria-hidden="true"
          >
            <defs>
              <linearGradient id={innerGradId} x1="100%" y1="0%" x2="0%" y2="100%">
                <stop offset="0%" stopColor="rgba(245, 158, 11, 0.85)" />
                <stop offset="100%" stopColor="rgba(29, 78, 216, 0.15)" />
              </linearGradient>
            </defs>
            <circle
              cx="32"
              cy="32"
              r="27"
              fill="none"
              stroke={`url(#${innerGradId})`}
              strokeWidth="1.6"
              strokeLinecap="round"
              strokeDasharray="65 105"
            />
          </svg>
        )}

        <div className="cg-loader-core">
          {logoUrl ? (
            <img src={logoUrl} alt="Company logo" />
          ) : (
            <Icon name="shield" size={iconSize} />
          )}
        </div>
      </div>
      {label && <span className="cg-loader-label">{label}</span>}
    </div>
  );
}
