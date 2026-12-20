import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <div className="start">
      <div className="card auth-card" style={{ textAlign: "center" }}>
        <h1>404</h1>
        <p className="muted">This page does not exist.</p>
        <div className="auth-footer"><Link to="/">Back to home</Link></div>
      </div>
    </div>
  );
}