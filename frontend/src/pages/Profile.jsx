import { vMobile, vName, vPassword } from "../validators";
import { useState } from "react";
import api, { errorText } from "../api";
import { useAuth } from "../auth/AuthContext";
import { useToast } from "../components/Toast";
import { ROLE_TONE } from "../labels";
import { Alert, Badge, Button, Card, Field, PageHeader } from "../components/ui";

function Details() {
  const { user, updateUser } = useAuth();
  const toast = useToast();
  const [form, setForm] = useState({ full_name: user.full_name, mobile: user.mobile || "" });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });
  const submit = async (e) => {
    e.preventDefault(); setError("");
    const found = {};
    const n = vName(form.full_name), m = vMobile(form.mobile);
    if (n) found.full_name = n;
    if (m) found.mobile = m;
    setErrors(found);
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      const res = await api.patch("/auth/profile", { full_name: form.full_name.trim(), mobile: form.mobile });
      updateUser({ ...user, ...res.data });
      toast.success("Profile updated");
    } catch (err) { setError(errorText(err)); } finally { setSaving(false); }
  };
  return (
    <Card title="Personal details">
      {error && <Alert>{error}</Alert>}
      <form onSubmit={submit} noValidate>
        <Field label="Full name" name="full_name" maxLength={100} value={form.full_name} onChange={change} error={errors.full_name} />
        <Field label="Mobile number" name="mobile" digitsOnly maxLength={10} value={form.mobile} onChange={change} error={errors.mobile} />
        <Field label="Email" value={user.email} readOnly disabled hint="Your email is your login and cannot be changed here." />
        <Button type="submit" loading={saving}>Save changes</Button>
      </form>
    </Card>
  );
}

function Password() {
  const toast = useToast();
  const empty = { current_password: "", new_password: "", confirm: "" };
  const [form, setForm] = useState(empty);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });
  const submit = async (e) => {
    e.preventDefault(); setError("");
    const found = {};
    if (!form.current_password) found.current_password = "Enter your current password.";
    const pw = vPassword(form.new_password, "New password");
    if (pw) found.new_password = pw;
    else if (form.new_password === form.current_password) found.new_password = "New password must be different from the current one.";
    if (form.confirm !== form.new_password) found.confirm = "Passwords do not match.";
    setErrors(found);
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      await api.post("/auth/change-password", { current_password: form.current_password, new_password: form.new_password });
      toast.success("Password changed");
      setForm(empty);
    } catch (err) { setError(errorText(err)); } finally { setSaving(false); }
  };
  return (
    <Card title="Change password">
      {error && <Alert>{error}</Alert>}
      <form onSubmit={submit} noValidate>
        <Field label="Current password" name="current_password" type="password" autoComplete="current-password" value={form.current_password} onChange={change} error={errors.current_password} />
        <Field label="New password" name="new_password" type="password" autoComplete="new-password" value={form.new_password} onChange={change} error={errors.new_password} hint="At least 8 characters, with letters and numbers" />
        <Field label="Confirm new password" name="confirm" type="password" autoComplete="new-password" value={form.confirm} onChange={change} error={errors.confirm} />
        <Button type="submit" loading={saving}>Change password</Button>
      </form>
    </Card>
  );
}

export default function Profile() {
  const { user } = useAuth();
  return (
    <>
      <PageHeader title="My Profile" subtitle={<>Signed in as {user.email} <Badge tone={ROLE_TONE[user.role]}>{user.role}</Badge></>} />
      <div className="grid-2" style={{ alignItems: "start" }}>
        <Details />
        <Password />
      </div>
    </>
  );
}
