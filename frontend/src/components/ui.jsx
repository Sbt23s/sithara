import { useEffect, useState } from "react";
import BrandLoader from "./BrandLoader";

// Small reusable building blocks. Every page uses these so the whole app looks the same.

export function PageHeader({ title, subtitle, actions }) {
    return (
        <div className="page-header">
            <div>
                <h1>{title}</h1>
                {subtitle && <p className="muted">{subtitle}</p>}
            </div>
            {actions && <div className="page-actions">{actions}</div>}
        </div>
    );
}

export function Card({ title, actions, children }) {
    return (
        <section className="card">
            {(title || actions) && (
                <div className="card-head">
                    <h3>{title}</h3>
                    {actions}
                </div>
            )}
            {children}
        </section>
    );
}

export function StatCard({ label, value, hint, tone = "blue" }) {
    return (
        <div className={`stat stat-${tone}`}>
            <div className="stat-label">{label}</div>
            <div className="stat-value">{value}</div>
            {hint && <div className="stat-hint">{hint}</div>}
        </div>
    );
}

// tone: green | amber | red | blue | gray
export function Badge({ tone = "gray", children }) {
    return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function Button({ variant = "primary", loading, children, className = "", ...props }) {
  return (
    <button className={`btn btn-${variant} ${className}`.trim()} {...props} disabled={loading || props.disabled}>
      {loading ? "Please wait…" : children}
    </button>
  );
}

export function EmptyState({ title, text }) {
    return (
        <div className="empty">
            <div className="empty-title">{title}</div>
            <p className="muted">{text}</p>
        </div>
    );
}

export function Spinner({ label = "" }) {
    return (
        <div className="cg-spinner-wrap">
            <BrandLoader size="xl" label={label} />
        </div>
    );
}


// Label + input + error message, all in one
export function Field({ label, error, hint, digitsOnly, onChange, ...props }) {
    // digitsOnly: silently drops letters/spaces as the user types (mobile numbers, pin codes ...)
    const handle = digitsOnly && onChange ? (e) => { e.target.value = e.target.value.replace(/\D/g, ""); onChange(e); } : onChange;
    const [show, setShow] = useState(false);
    const isPw = props.type === "password";
    const input = (
        <input className={`input${error ? " input-error" : ""}${isPw ? " input-pw" : ""}`} aria-invalid={error ? "true" : undefined}
               inputMode={digitsOnly ? "numeric" : props.inputMode} onChange={handle} {...props} type={isPw && show ? "text" : props.type} />
    );
    return (
        <label className="field">
            <span className="field-label">{label}</span>
            {isPw ? (
                <span className="pw-wrap">
                    {input}
                    <button type="button" className="pw-toggle" aria-label={show ? "Hide password" : "Show password"} title={show ? "Hide password" : "Show password"}
                            onClick={(e) => { e.preventDefault(); setShow((v) => !v); }}>
                        {show ? (
                            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>
                        ) : (
                            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                        )}
                    </button>
                </span>
            ) : input}
            {error ? <span className="field-error">{error}</span> : hint && <span className="field-hint">{hint}</span>}
        </label>
    );
}

// tone: red | green | amber
export function Alert({ tone = "red", children }) {
    return <div className={`alert alert-${tone}`} role="alert">{children}</div>;
}
export function Select({ label, error, hint, children, ...props }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <select className={`input${error ? " input-error" : ""}`} {...props}>{children}</select>
      {error ? <span className="field-error">{error}</span> : hint && <span className="field-hint">{hint}</span>}
    </label>
  );
}

export function Textarea({ label, error, hint, ...props }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <textarea className={`input${error ? " input-error" : ""}`} rows={3} {...props} />
      {error ? <span className="field-error">{error}</span> : hint && <span className="field-hint">{hint}</span>}
    </label>
  );
}

// A pop-up window. Closes with the X, the Esc key, or a click outside.
export function Modal({ title, onClose, children, footer, wide }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => { document.removeEventListener("keydown", onKey); document.body.style.overflow = ""; };
  }, [onClose]);
  return (
    <div className="modal-backdrop" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className={`modal${wide ? " modal-wide" : ""}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head">
          <h3>{title}</h3>
          <button className="icon-btn" onClick={onClose} aria-label="Close">✕</button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  );
}

// "Showing 1-15 of 40  [Previous] Page 1 of 3 [Next]"
export function Pagination({ total, limit, offset, onChange }) {
  if (!total) return null;
  const page = Math.floor(offset / limit) + 1;
  const pages = Math.ceil(total / limit);
  return (
    <div className="pager">
      <span className="muted">Showing {offset + 1}-{Math.min(offset + limit, total)} of {total}</span>
      {pages > 1 && (
        <div className="row">
          <Button variant="secondary" disabled={page <= 1} onClick={() => onChange(offset - limit)}>Previous</Button>
          <span>Page {page} of {pages}</span>
          <Button variant="secondary" disabled={page >= pages} onClick={() => onChange(offset + limit)}>Next</Button>
        </div>
      )}
    </div>
  );
}

// A horizontal bar showing value out of max
export function ProgressBar({ value, max, tone = "blue" }) {
  const pct = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0;
  return (
    <div className="bar" role="progressbar" aria-valuenow={pct} aria-valuemin="0" aria-valuemax="100">
      <div className={`bar-fill bar-${tone}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

// Shown when a page could not load its data
export function ErrorState({ message, onRetry }) {
  return (
    <div className="card">
      <Alert>{message}</Alert>
      <div style={{ marginTop: 12 }}><Button variant="secondary" onClick={onRetry}>Try again</Button></div>
    </div>
  );
}
