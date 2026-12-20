import { useState } from "react";
import api, { errorText } from "../api";
import { downloadFile } from "../utils";
import { Button } from "./ui";
import { useToast } from "./Toast";

// Downloads a PDF report from the API (needs the login token, so a plain link will not work)
export default function PdfButton({ path, name, children = "Download PDF", variant = "secondary", className = "" }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const click = async () => {
    setBusy(true);
    try { await downloadFile(api, path, name); }
    catch (err) { toast.error(errorText(err?.response?.data instanceof Blob ? { response: { data: { detail: "Could not create the report." } } } : err)); }
    finally { setBusy(false); }
  };
  return <Button variant={variant} className={className} loading={busy} onClick={click}>{children}</Button>;
};
