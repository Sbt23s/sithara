// Input checks shared by all forms. They mirror the server rules, so the customer sees the problem
// immediately and in plain words. Each function returns an error text, or "" when the value is fine.
const BAD_NAME = /[\d<>{}[\]\\/@#$%^&*=+|~`_;:!?()"]/;
const COMMON = ["password", "password1", "12345678", "123456789", "qwerty123", "11111111", "abcd1234", "admin123", "welcome1", "iloveyou"];

export const vName = (v, label = "Full name", required = true) => {
  const s = (v || "").trim().replace(/\s+/g, " ");
  if (!s) return required ? `${label} is required.` : "";
  if (s.length < 2) return `${label} must be at least 2 characters.`;
  if (s.length > 100) return `${label} must be at most 100 characters.`;
  if (!/[^\W\d_]/u.test(s) || BAD_NAME.test(s)) return `${label} can contain only letters, spaces and . ' -`;
  return "";
};
export const vEmail = (v) => {
  const s = (v || "").trim();
  if (!s) return "Email address is required.";
  if (s.length > 150 || !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(s)) return "Enter a valid email address (for example name@example.com).";
  return "";
};
export const vMobile = (v) => {
  const s = (v || "").trim();
  if (!s) return "Mobile number is required.";
  if (!/^\d+$/.test(s)) return "Mobile number can contain digits only.";
  if (s.length !== 10) return `Mobile number must be exactly 10 digits (you typed ${s.length}).`;
  if (!/^[6-9]/.test(s)) return "Mobile number must start with 6, 7, 8 or 9.";
  return "";
};
export const vPassword = (v, label = "Password") => {
  const s = v || "";
  if (!s) return `${label} is required.`;
  if (s.length < 8) return `${label} must be at least 8 characters.`;
  if (s.length > 72) return `${label} must be at most 72 characters.`;
  if (s !== s.trim()) return `${label} cannot start or end with a space.`;
  if (!/[A-Za-z]/.test(s) || !/\d/.test(s)) return `${label} must contain both letters and numbers.`;
  if (COMMON.includes(s.toLowerCase())) return `${label} is too common. Choose something harder to guess.`;
  return "";
};
export const vPolicyNo = (v) => {
  const s = (v || "").trim();
  if (!s) return "Policy number is required.";
  if (!/^[A-Za-z0-9][A-Za-z0-9\-/ ]{2,59}$/.test(s)) return "Policy number can contain only letters, numbers, - and / (3 to 60 characters).";
  return "";
};
export const vVehicle = (v, required = true) => {
  const s = (v || "").trim().toUpperCase().replace(/[\s-]+/g, "");
  if (!s) return required ? "Vehicle registration number is required." : "";
  if (!(/^[A-Z]{2}\d{1,2}[A-Z]{0,3}\d{1,4}$/.test(s) || /^\d{2}BH\d{4}[A-Z]{1,2}$/.test(s))) return "Enter a valid registration number (example: TN38AB1234).";
  return "";
};
export const vAmount = (v, label, { min = 1, max = 1e10 } = {}) => {
  if (v === "" || v === null || v === undefined) return `${label} is required.`;
  const n = Number(v);
  if (!Number.isFinite(n)) return `${label} must be a number.`;
  if (n < min) return `${label} must be at least Rs. ${min.toLocaleString("en-IN")}.`;
  if (n > max) return `${label} is too large (maximum Rs. ${max.toLocaleString("en-IN")}).`;
  return "";
};
export const vInvoice = (v) => {
  const s = (v || "").trim();
  if (!s) return "";
  return /^[A-Za-z0-9][A-Za-z0-9\-/ ]{2,59}$/.test(s) ? "" : "Invoice number can contain only letters, numbers, - and / (3 to 60 characters).";
};
export const vText = (v, label, { min = 1, max = 500, required = true } = {}) => {
  const s = (v || "").trim();
  if (!s) return required ? `${label} is required.` : "";
  if (s.length < min) return `${label} must be at least ${min} characters (you typed ${s.length}).`;
  if (s.length > max) return `${label} must be at most ${max} characters.`;
  return "";
};
export const vUrl = (v) => {
  const s = (v || "").trim();
  if (!s) return "";
  try { const u = new URL(s); return /^https?:$/.test(u.protocol) && u.hostname.includes(".") ? "" : "Website must start with http:// or https:// and be a real address."; }
  catch { return "Website must start with http:// or https:// and be a real address."; }
};
export const digitsOnly = (v) => String(v || "").replace(/\D/g, "");
