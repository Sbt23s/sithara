import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorText } from "../api";
import BrandLoader from "../components/BrandLoader";
import { useToast } from "../components/Toast";
import {
  Alert,
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Modal,
  PageHeader,
  Select,
  StatCard,
  Textarea,
} from "../components/ui";
import { dateTimeText } from "../utils";

const TYPE_LABEL = {
  document: "Document",
  faq: "FAQ",
  app_info: "App Info",
  policy_guide: "Policy Guide",
};

const ROLE_OPTIONS = [
  ["all", "All Roles (Customer, Reviewer, Admin)"],
  ["user", "Customer Only"],
  ["reviewer,admin", "Reviewer & Admin Only"],
  ["admin", "Admin Only"],
  ["user,admin", "Customer & Admin"],
];

export default function AdminKnowledgeBase() {
  const toast = useToast();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [filters, setFilters] = useState({ q: "", doc_type: "", role: "" });

  const [modalMode, setModalMode] = useState(null); // "doc" | "faq" | "app" | "edit" | "chunks"
  const [busy, setBusy] = useState(false);

  // Forms
  const [docForm, setDocForm] = useState({
    title: "",
    category: "Policy Documents",
    doc_type: "document",
    allowed_roles: "all",
    language: "en",
    tags: "",
    text_content: "",
    file: null,
  });
  const [faqForm, setFaqForm] = useState({
    question: "",
    answer: "",
    category: "FAQ",
    allowed_roles: "all",
    language: "en",
    tags: "",
  });
  const [appForm, setAppForm] = useState({
    title: "",
    content: "",
    doc_type: "app_info",
    category: "Application Info",
    allowed_roles: "all",
    language: "en",
    tags: "",
  });
  const [editItem, setEditItem] = useState(null);
  const [chunksData, setChunksData] = useState(null);

  // RAG Retrieval Tester
  const [ragQuery, setRagQuery] = useState("");
  const [ragRole, setRagRole] = useState("admin");
  const [ragHits, setRagHits] = useState(null);
  const [ragTesting, setRagTesting] = useState(false);

  const load = useCallback(async () => {
    setError("");
    try {
      const params = {};
      if (filters.q.trim()) params.q = filters.q.trim();
      if (filters.doc_type) params.doc_type = filters.doc_type;
      if (filters.role) params.role = filters.role;
      const res = await api.get("/admin/chatbot/kb", { params });
      setData(res.data);
    } catch (err) {
      setError(errorText(err));
    }
  }, [filters]);

  useEffect(() => {
    load();
  }, [load]);

  const uploadDoc = async (e) => {
    e.preventDefault();
    if (!docForm.title.trim()) return toast.error("Enter a document title.");
    if (!docForm.file && docForm.text_content.trim().length < 10) {
      return toast.error("Upload a file or enter at least 10 characters of text.");
    }
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("title", docForm.title.trim());
      fd.append("category", docForm.category.trim() || "General");
      fd.append("doc_type", docForm.doc_type);
      fd.append("allowed_roles", docForm.allowed_roles);
      fd.append("language", docForm.language);
      fd.append("tags", docForm.tags);
      fd.append("text_content", docForm.text_content);
      if (docForm.file) fd.append("file", docForm.file);
      await api.post("/admin/chatbot/kb/document", fd);
      toast.success("Document indexed into Knowledge Base.");
      setModalMode(null);
      setDocForm({ title: "", category: "Policy Documents", doc_type: "document", allowed_roles: "all", language: "en", tags: "", text_content: "", file: null });
      load();
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  const submitFaq = async (e) => {
    e.preventDefault();
    if (faqForm.question.trim().length < 4 || faqForm.answer.trim().length < 4) {
      return toast.error("Enter both question and answer.");
    }
    setBusy(true);
    try {
      await api.post("/admin/chatbot/kb/faq", faqForm);
      toast.success("FAQ added and indexed.");
      setModalMode(null);
      setFaqForm({ question: "", answer: "", category: "FAQ", allowed_roles: "all", language: "en", tags: "" });
      load();
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  const submitAppInfo = async (e) => {
    e.preventDefault();
    if (appForm.title.trim().length < 2 || appForm.content.trim().length < 10) {
      return toast.error("Enter title and content (min 10 chars).");
    }
    setBusy(true);
    try {
      await api.post("/admin/chatbot/kb/app-info", appForm);
      toast.success("Application info added and indexed.");
      setModalMode(null);
      setAppForm({ title: "", content: "", doc_type: "app_info", category: "Application Info", allowed_roles: "all", language: "en", tags: "" });
      load();
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  const saveEdit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.put(`/admin/chatbot/kb/${editItem.id}`, {
        title: editItem.title,
        category: editItem.category,
        content: editItem.content,
        question: editItem.question,
        answer: editItem.answer,
        tags: editItem.tags,
        language: editItem.language,
        allowed_roles: editItem.allowed_roles,
        is_active: editItem.is_active,
      });
      toast.success("Knowledge entry updated & re-indexed.");
      setModalMode(null);
      load();
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  const toggleActive = async (item) => {
    try {
      await api.put(`/admin/chatbot/kb/${item.id}`, { is_active: !item.is_active });
      toast.success(item.is_active ? "Entry paused from RAG." : "Entry activated in RAG.");
      load();
    } catch (err) {
      toast.error(errorText(err));
    }
  };

  const removeItem = async (item) => {
    if (!window.confirm(`Delete "${item.title}" and all its RAG chunks?`)) return;
    try {
      await api.delete(`/admin/chatbot/kb/${item.id}`);
      toast.success("Knowledge entry deleted.");
      load();
    } catch (err) {
      toast.error(errorText(err));
    }
  };

  const inspectChunks = async (item) => {
    setModalMode("chunks");
    setChunksData(null);
    try {
      const res = await api.get(`/admin/chatbot/kb/${item.id}/chunks`);
      setChunksData(res.data);
    } catch (err) {
      toast.error(errorText(err));
      setModalMode(null);
    }
  };

  const runRagTest = async (e) => {
    e.preventDefault();
    if (!ragQuery.trim()) return;
    setRagTesting(true);
    try {
      const res = await api.post("/admin/chatbot/kb/test-search", { query: ragQuery.trim(), role: ragRole, top_k: 5 });
      setRagHits(res.data.hits || []);
    } catch (err) {
      toast.error(errorText(err));
    } finally {
      setRagTesting(false);
    }
  };

  const header = (
    <PageHeader
      title="Knowledge Base & RAG"
      subtitle="Upload documents, manage FAQs & application guides, control role visibility, and test semantic retrieval."
      actions={
        <>
          <Button onClick={() => setModalMode("doc")}>+ Upload Document</Button>
          <Button variant="secondary" onClick={() => setModalMode("faq")}>+ Add FAQ</Button>
          <Button variant="secondary" onClick={() => setModalMode("app")}>+ Add App Info</Button>
          <Link className="btn btn-secondary" to="/admin/chatbot">AI Settings</Link>
        </>
      }
    />
  );

  if (error && !data) return <>{header}<ErrorState message={error} onRetry={load} /></>;
  if (!data) {
    return (
      <>
        {header}
        <Card><div style={{ padding: 36, display: "grid", placeItems: "center" }}><BrandLoader size="lg" label="Loading Knowledge Base..." /></div></Card>
      </>
    );
  }

  return (
    <>
      {header}

      <div className="grid-4">
        <StatCard label="Knowledge Entries" value={data.stats.total_docs} tone="blue" />
        <StatCard label="Active in RAG" value={data.stats.active_docs} tone="green" />
        <StatCard label="Indexed Chunks" value={data.stats.total_chunks} tone="amber" hint="Hybrid TF-IDF + Tamil/EN expansion" />
        <StatCard label="Supported Formats" value="8 types" tone="blue" hint="PDF, DOCX, TXT, MD, CSV, JSON, PNG, JPG" />
      </div>

      {/* RAG Tester */}
      <Card title="Test Role-Scoped RAG Retrieval (English & தமிழ்)">
        <form className="filters" onSubmit={runRagTest}>
          <div className="grow">
            <Field
              label="Test Query"
              placeholder="Ask e.g. 'How does OCR work?' or 'அட்மின் பொறுப்புகள் என்ன?'"
              value={ragQuery}
              onChange={(e) => setRagQuery(e.target.value)}
            />
          </div>
          <Select label="Simulate Role" value={ragRole} onChange={(e) => setRagRole(e.target.value)}>
            <option value="user">Customer (user)</option>
            <option value="reviewer">Reviewer (reviewer)</option>
            <option value="admin">Administrator (admin)</option>
          </Select>
          <Button type="submit" loading={ragTesting}>Test RAG Search</Button>
        </form>

        {ragHits !== null && (
          ragHits.length === 0 ? (
            <Alert tone="amber">No chunks matched for role <strong>{ragRole}</strong>.</Alert>
          ) : (
            <div style={{ display: "grid", gap: 8, marginTop: 10 }}>
              {ragHits.map((h) => (
                <div key={h.chunk_id} style={{ border: "1px solid var(--border)", borderRadius: 8, padding: 10, background: "#f8fafc" }}>
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 4 }}>
                    <strong>{h.title}</strong>
                    <span className="row">
                      <Badge tone="blue">roles: {h.allowed_roles}</Badge>
                      <Badge tone="green">score: {h.score}</Badge>
                    </span>
                  </div>
                  <div className="small muted">{h.chunk_text.slice(0, 260)}{h.chunk_text.length > 260 ? "..." : ""}</div>
                </div>
              ))}
            </div>
          )
        )}
      </Card>

      {/* Filter + Table */}
      <Card title="Knowledge Base Entries">
        <div className="filters">
          <div className="grow">
            <Field
              label="Search"
              placeholder="Search title, category, tags or content..."
              value={filters.q}
              onChange={(e) => setFilters({ ...filters, q: e.target.value })}
            />
          </div>
          <Select label="Type" value={filters.doc_type} onChange={(e) => setFilters({ ...filters, doc_type: e.target.value })}>
            <option value="">All Types</option>
            <option value="document">Document</option>
            <option value="faq">FAQ</option>
            <option value="app_info">App Info</option>
            <option value="policy_guide">Policy Guide</option>
          </Select>
          <Select label="Role Visibility" value={filters.role} onChange={(e) => setFilters({ ...filters, role: e.target.value })}>
            <option value="">Any Role</option>
            <option value="all">All Roles</option>
            <option value="user">Customer</option>
            <option value="reviewer">Reviewer</option>
            <option value="admin">Admin</option>
          </Select>
        </div>

        {data.items.length === 0 ? (
          <EmptyState title="No matching entries" text="Add a document, FAQ, or application guide to power the AI assistant." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Title</th>
                  <th>Type</th>
                  <th>Category</th>
                  <th>Role Scope</th>
                  <th>Lang</th>
                  <th>Chunks</th>
                  <th>Status</th>
                  <th>Updated</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <strong>{item.title}</strong>
                      {item.source_filename && <div className="cell-sub">{item.source_filename}</div>}
                    </td>
                    <td><Badge tone="blue">{TYPE_LABEL[item.doc_type] || item.doc_type}</Badge></td>
                    <td>{item.category}</td>
                    <td><code>{item.allowed_roles}</code></td>
                    <td>{item.language}</td>
                    <td>
                      <button type="button" className="linklike" onClick={() => inspectChunks(item)}>
                        {item.chunk_count} chunks
                      </button>
                    </td>
                    <td>
                      <Badge tone={item.is_active ? "green" : "gray"}>{item.is_active ? "Active" : "Paused"}</Badge>
                    </td>
                    <td className="nowrap">{dateTimeText(item.updated_at)}</td>
                    <td className="nowrap">
                      <div className="row" style={{ gap: 6 }}>
                        <Button variant="secondary" className="btn-sm" onClick={() => { setEditItem({ ...item }); setModalMode("edit"); }}>Edit</Button>
                        <Button variant="secondary" className="btn-sm" onClick={() => toggleActive(item)}>{item.is_active ? "Pause" : "Enable"}</Button>
                        <Button variant="danger" className="btn-sm" onClick={() => removeItem(item)}>Delete</Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Upload Document Modal */}
      {modalMode === "doc" && (
        <Modal
          title="Upload Knowledge Base Document"
          onClose={() => !busy && setModalMode(null)}
          footer={
            <>
              <Button variant="secondary" disabled={busy} onClick={() => setModalMode(null)}>Cancel</Button>
              <Button loading={busy} onClick={uploadDoc}>Upload & Index</Button>
            </>
          }
        >
          {busy ? (
            <div style={{ padding: 28, display: "grid", placeItems: "center" }}>
              <BrandLoader size="md" label="Extracting text & indexing RAG chunks..." />
            </div>
          ) : (
            <form onSubmit={uploadDoc}>
              <Field label="Title" value={docForm.title} onChange={(e) => setDocForm({ ...docForm, title: e.target.value })} required />
              <div className="form-grid">
                <Field label="Category" value={docForm.category} onChange={(e) => setDocForm({ ...docForm, category: e.target.value })} />
                <Select label="Role Visibility" value={docForm.allowed_roles} onChange={(e) => setDocForm({ ...docForm, allowed_roles: e.target.value })}>
                  {ROLE_OPTIONS.map(([val, lbl]) => <option key={val} value={val}>{lbl}</option>)}
                </Select>
                <Select label="Language" value={docForm.language} onChange={(e) => setDocForm({ ...docForm, language: e.target.value })}>
                  <option value="en">English</option>
                  <option value="ta">Tamil</option>
                  <option value="bilingual">Bilingual (EN + TA)</option>
                </Select>
                <Field label="Tags (comma separated)" value={docForm.tags} onChange={(e) => setDocForm({ ...docForm, tags: e.target.value })} />
              </div>
              <label className="field">
                <span className="field-label">Upload File (PDF, DOCX, TXT, MD, CSV, JSON, PNG, JPG — max 10 MB)</span>
                <input
                  className="input"
                  type="file"
                  accept=".pdf,.docx,.txt,.md,.csv,.json,.png,.jpg,.jpeg,.jfif,.webp,.gif,.bmp,.tif,.tiff"
                  onChange={(e) => setDocForm({ ...docForm, file: e.target.files?.[0] || null })}
                />
              </label>
              <Textarea
                label="Or Paste / Supplement Text Content"
                rows={4}
                value={docForm.text_content}
                onChange={(e) => setDocForm({ ...docForm, text_content: e.target.value })}
              />
            </form>
          )}
        </Modal>
      )}

      {/* Add FAQ Modal */}
      {modalMode === "faq" && (
        <Modal
          title="Add FAQ Entry"
          onClose={() => !busy && setModalMode(null)}
          footer={
            <>
              <Button variant="secondary" disabled={busy} onClick={() => setModalMode(null)}>Cancel</Button>
              <Button loading={busy} onClick={submitFaq}>Save FAQ</Button>
            </>
          }
        >
          <form onSubmit={submitFaq}>
            <Field label="Question" value={faqForm.question} onChange={(e) => setFaqForm({ ...faqForm, question: e.target.value })} required />
            <Textarea label="Answer" rows={4} value={faqForm.answer} onChange={(e) => setFaqForm({ ...faqForm, answer: e.target.value })} required />
            <div className="form-grid">
              <Field label="Category" value={faqForm.category} onChange={(e) => setFaqForm({ ...faqForm, category: e.target.value })} />
              <Select label="Role Visibility" value={faqForm.allowed_roles} onChange={(e) => setFaqForm({ ...faqForm, allowed_roles: e.target.value })}>
                {ROLE_OPTIONS.map(([val, lbl]) => <option key={val} value={val}>{lbl}</option>)}
              </Select>
              <Select label="Language" value={faqForm.language} onChange={(e) => setFaqForm({ ...faqForm, language: e.target.value })}>
                <option value="en">English</option>
                <option value="ta">Tamil</option>
                <option value="bilingual">Bilingual</option>
              </Select>
              <Field label="Tags" value={faqForm.tags} onChange={(e) => setFaqForm({ ...faqForm, tags: e.target.value })} />
            </div>
          </form>
        </Modal>
      )}

      {/* Add App Info Modal */}
      {modalMode === "app" && (
        <Modal
          title="Add Application Info / Guide"
          onClose={() => !busy && setModalMode(null)}
          footer={
            <>
              <Button variant="secondary" disabled={busy} onClick={() => setModalMode(null)}>Cancel</Button>
              <Button loading={busy} onClick={submitAppInfo}>Save & Index</Button>
            </>
          }
        >
          <form onSubmit={submitAppInfo}>
            <Field label="Title" value={appForm.title} onChange={(e) => setAppForm({ ...appForm, title: e.target.value })} required />
            <Textarea label="Content" rows={5} value={appForm.content} onChange={(e) => setAppForm({ ...appForm, content: e.target.value })} required />
            <div className="form-grid">
              <Select label="Entry Type" value={appForm.doc_type} onChange={(e) => setAppForm({ ...appForm, doc_type: e.target.value })}>
                <option value="app_info">Application Info</option>
                <option value="policy_guide">Policy / Process Guide</option>
              </Select>
              <Select label="Role Visibility" value={appForm.allowed_roles} onChange={(e) => setAppForm({ ...appForm, allowed_roles: e.target.value })}>
                {ROLE_OPTIONS.map(([val, lbl]) => <option key={val} value={val}>{lbl}</option>)}
              </Select>
              <Field label="Category" value={appForm.category} onChange={(e) => setAppForm({ ...appForm, category: e.target.value })} />
              <Select label="Language" value={appForm.language} onChange={(e) => setAppForm({ ...appForm, language: e.target.value })}>
                <option value="en">English</option>
                <option value="ta">Tamil</option>
                <option value="bilingual">Bilingual</option>
              </Select>
            </div>
          </form>
        </Modal>
      )}

      {/* Edit Modal */}
      {modalMode === "edit" && editItem && (
        <Modal
          title="Edit Knowledge Base Entry"
          wide
          onClose={() => !busy && setModalMode(null)}
          footer={
            <>
              <Button variant="secondary" disabled={busy} onClick={() => setModalMode(null)}>Cancel</Button>
              <Button loading={busy} onClick={saveEdit}>Save & Re-index</Button>
            </>
          }
        >
          <form onSubmit={saveEdit}>
            <Field label="Title" value={editItem.title} onChange={(e) => setEditItem({ ...editItem, title: e.target.value })} required />
            {editItem.doc_type === "faq" ? (
              <>
                <Field label="Question" value={editItem.question || ""} onChange={(e) => setEditItem({ ...editItem, question: e.target.value })} />
                <Textarea label="Answer" rows={4} value={editItem.answer || ""} onChange={(e) => setEditItem({ ...editItem, answer: e.target.value })} />
              </>
            ) : (
              <Textarea label="Content" rows={7} value={editItem.content} onChange={(e) => setEditItem({ ...editItem, content: e.target.value })} />
            )}
            <div className="form-grid">
              <Field label="Category" value={editItem.category} onChange={(e) => setEditItem({ ...editItem, category: e.target.value })} />
              <Select label="Role Visibility" value={editItem.allowed_roles} onChange={(e) => setEditItem({ ...editItem, allowed_roles: e.target.value })}>
                {ROLE_OPTIONS.map(([val, lbl]) => <option key={val} value={val}>{lbl}</option>)}
              </Select>
              <Select label="Language" value={editItem.language} onChange={(e) => setEditItem({ ...editItem, language: e.target.value })}>
                <option value="en">English</option>
                <option value="ta">Tamil</option>
                <option value="bilingual">Bilingual</option>
              </Select>
              <Field label="Tags" value={editItem.tags || ""} onChange={(e) => setEditItem({ ...editItem, tags: e.target.value })} />
            </div>
          </form>
        </Modal>
      )}

      {/* Inspect Chunks Modal */}
      {modalMode === "chunks" && (
        <Modal
          title={chunksData ? `Indexed Chunks: ${chunksData.document.title}` : "Loading Chunks..."}
          wide
          onClose={() => setModalMode(null)}
          footer={<Button variant="secondary" onClick={() => setModalMode(null)}>Close</Button>}
        >
          {!chunksData ? (
            <div style={{ padding: 24, display: "grid", placeItems: "center" }}><BrandLoader size="md" label="Loading RAG chunks..." /></div>
          ) : (
            <div style={{ display: "grid", gap: 10 }}>
              {chunksData.chunks.map((ch) => (
                <div key={ch.id} style={{ border: "1px solid var(--border)", borderRadius: 8, padding: 12, background: "#f8fafc" }}>
                  <div className="small muted" style={{ marginBottom: 4 }}>Chunk #{ch.chunk_index + 1} · {ch.chunk_tokens} tokens</div>
                  <div style={{ whiteSpace: "pre-wrap", fontSize: 13 }}>{ch.chunk_text}</div>
                </div>
              ))}
            </div>
          )}
        </Modal>
      )}
    </>
  );
}
