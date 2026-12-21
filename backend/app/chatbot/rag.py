"""Knowledge Base document parsing, chunking, role-scoped hybrid RAG retrieval, and starter KB seeding."""
import csv
import io
import json
import os
import re
import uuid
import xml.etree.ElementTree as ET
import zipfile
from typing import Any, Dict, List, Optional
import numpy as np
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from app.db import execute, query
from .language import expand_query_for_search
from .rbac import kb_role_allowed


SUPPORTED_DOC_EXTS = {".txt", ".md", ".csv", ".json", ".pdf", ".docx", ".png", ".jpg", ".jpeg"}


def extract_text_from_bytes(filename: str, raw: bytes) -> str:
    """Extract clean readable text from TXT, MD, CSV, JSON, PDF, DOCX, or PNG/JPG images."""
    ext = os.path.splitext(filename or "")[1].lower()
    from app.imaging import IMAGE_EXTS
    if ext in IMAGE_EXTS:
        ext = ".jpg"
    if ext not in SUPPORTED_DOC_EXTS:
        raise ValueError(f"Unsupported file format '{ext}'. Supported: {', '.join(sorted(SUPPORTED_DOC_EXTS))}")

    if ext in (".txt", ".md"):
        return raw.decode("utf-8", errors="replace").strip()

    if ext == ".json":
        try:
            obj = json.loads(raw.decode("utf-8", errors="replace"))
            return json.dumps(obj, indent=2, ensure_ascii=False)
        except Exception:
            return raw.decode("utf-8", errors="replace").strip()

    if ext == ".csv":
        text = raw.decode("utf-8", errors="replace")
        rows = list(csv.reader(io.StringIO(text)))
        if not rows:
            return ""
        headers = rows[0]
        lines = []
        for row in rows[1:]:
            pairs = [f"{headers[i] if i < len(headers) else f'Col{i+1}'}: {val}" for i, val in enumerate(row) if val.strip()]
            if pairs:
                lines.append(" | ".join(pairs))
        return "\n".join(lines) or text

    if ext == ".docx":
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            xml_bytes = zf.read("word/document.xml")
        tree = ET.fromstring(xml_bytes)
        paragraphs = []
        for p in tree.iter():
            if p.tag.endswith("}p"):
                texts = [t.text for t in p.iter() if t.tag.endswith("}t") and t.text]
                if texts:
                    paragraphs.append("".join(texts))
        return "\n".join(paragraphs).strip()

    if ext == ".pdf":
        reader = PdfReader(io.BytesIO(raw))
        pages = [(pg.extract_text() or "").strip() for pg in reader.pages]
        joined = "\n\n".join(p for p in pages if p).strip()
        if len(joined) >= 40:
            return joined
        # Fallback to RapidOCR for scanned PDFs
        return _ocr_bytes(".pdf", raw)

    # Any picture -> JPG -> OCR
    from app.imaging import to_jpg
    return _ocr_bytes(".jpg", to_jpg(raw))


def _ocr_bytes(ext: str, raw: bytes) -> str:
    from app import ocr as ocr_engine
    tmp_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads", "tmp_kb"))
    os.makedirs(tmp_dir, exist_ok=True)
    tmp_path = os.path.join(tmp_dir, f"kb-{uuid.uuid4().hex}{ext}")
    with open(tmp_path, "wb") as fh:
        fh.write(raw)
    try:
        res = ocr_engine.analyze(tmp_path)
        return (res.get("raw_text") or "").strip()
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass


def chunk_text(text: str, max_chars: int = 700, overlap: int = 120) -> List[str]:
    """Split text cleanly into overlapping semantic chunks."""
    clean = re.sub(r"\r\n?", "\n", (text or "").strip())
    clean = re.sub(r"\n{3,}", "\n\n", clean)
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]

    paragraphs = [p.strip() for p in clean.split("\n\n") if p.strip()]
    chunks: List[str] = []
    buf = ""

    def flush_long(block: str):
        start = 0
        n = len(block)
        while start < n:
            end = min(start + max_chars, n)
            if end < n:
                cut = max(block.rfind(". ", start + int(max_chars * 0.5), end), block.rfind(" ", start + int(max_chars * 0.6), end))
                if cut > start:
                    end = cut + 1
            piece = block[start:end].strip()
            if piece:
                chunks.append(piece)
            if end >= n:
                break
            start = max(end - overlap, start + 1)

    for p in paragraphs:
        if len(p) > max_chars:
            if buf:
                chunks.append(buf.strip())
                buf = ""
            flush_long(p)
        elif not buf:
            buf = p
        elif len(buf) + len(p) + 2 <= max_chars:
            buf = f"{buf}\n\n{p}"
        else:
            chunks.append(buf.strip())
            tail = buf[-overlap:] if len(buf) > overlap else buf
            buf = f"{tail}\n\n{p}" if len(tail) + len(p) + 2 <= max_chars else p

    if buf.strip():
        chunks.append(buf.strip())
    return chunks


def reindex_document(doc_id: int, content: str, allowed_roles: str) -> int:
    """Replace all chunks for doc_id and return chunk count."""
    execute("DELETE FROM chatbot_kb_chunks WHERE document_id=%s", (doc_id,))
    pieces = chunk_text(content)
    for idx, ch in enumerate(pieces):
        tokens = len(re.findall(r"\w+", ch))
        execute(
            """INSERT INTO chatbot_kb_chunks (document_id, chunk_index, chunk_text, chunk_tokens, allowed_roles)
               VALUES (%s, %s, %s, %s, %s)""",
            (doc_id, idx, ch, tokens, allowed_roles or "all"),
        )
    execute("UPDATE chatbot_kb_documents SET chunk_count=%s WHERE id=%s", (len(pieces), doc_id))
    return len(pieces)


def create_kb_entry(
    *,
    title: str,
    doc_type: str,
    category: str,
    content: str,
    allowed_roles: str = "all",
    language: str = "en",
    tags: Optional[str] = None,
    question: Optional[str] = None,
    answer: Optional[str] = None,
    source_filename: Optional[str] = None,
    file_ext: Optional[str] = None,
    file_size: Optional[int] = None,
    user_id: Optional[int] = None,
) -> int:
    doc_id = execute(
        """INSERT INTO chatbot_kb_documents
           (title, doc_type, category, source_filename, file_ext, file_size, content, question, answer, tags, language, allowed_roles, is_active, created_by, updated_by)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1,%s,%s)""",
        (
            title[:200],
            doc_type,
            (category or "General")[:80],
            source_filename,
            file_ext,
            file_size,
            content,
            question[:500] if question else None,
            answer,
            tags[:300] if tags else None,
            language if language in ("en", "ta", "bilingual") else "en",
            allowed_roles or "all",
            user_id,
            user_id,
        ),
    )
    reindex_document(doc_id, content, allowed_roles or "all")
    return doc_id


def retrieve_kb(query_text: str, user_role: str, top_k: int = 5, min_score: float = 0.05) -> List[Dict[str, Any]]:
    """Hybrid TF-IDF (word + char_wb) + keyword overlap search strictly filtered by user_role."""
    if not query_text or not query_text.strip():
        return []

    rows = query(
        """SELECT c.id AS chunk_id, c.document_id, c.chunk_index, c.chunk_text, c.allowed_roles,
                  d.title, d.doc_type, d.category, d.tags, d.language, d.question, d.answer
           FROM chatbot_kb_chunks c
           JOIN chatbot_kb_documents d ON d.id = c.document_id
           WHERE d.is_active = 1"""
    ) or []

    allowed_rows = [r for r in rows if kb_role_allowed(r["allowed_roles"], user_role)]
    if not allowed_rows:
        return []

    expanded = expand_query_for_search(query_text)
    corpus = [
        f"{r['title']} {r['category']} {r['tags'] or ''} {r['chunk_text']}".strip()
        for r in allowed_rows
    ]

    try:
        word_vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, lowercase=True)
        w_mat = word_vec.fit_transform(corpus + [expanded])
        w_sims = cosine_similarity(w_mat[-1], w_mat[:-1])[0]
    except Exception:
        w_sims = np.zeros(len(allowed_rows))

    try:
        char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, lowercase=True)
        c_mat = char_vec.fit_transform(corpus + [expanded])
        c_sims = cosine_similarity(c_mat[-1], c_mat[:-1])[0]
    except Exception:
        c_sims = np.zeros(len(allowed_rows))

    q_tokens = set(re.findall(r"[a-zA-Z0-9\u0B80-\u0BFF]{2,}", expanded.lower()))

    scored: List[Dict[str, Any]] = []
    for idx, r in enumerate(allowed_rows):
        doc_tokens = set(re.findall(r"[a-zA-Z0-9\u0B80-\u0BFF]{2,}", corpus[idx].lower()))
        title_tokens = set(re.findall(r"[a-zA-Z0-9\u0B80-\u0BFF]{2,}", f"{r['title']} {r['tags'] or ''}".lower()))
        overlap = (len(q_tokens & doc_tokens) / max(1, len(q_tokens))) if q_tokens else 0.0
        title_boost = 0.15 * (len(q_tokens & title_tokens) / max(1, len(q_tokens))) if q_tokens else 0.0
        score = float(0.60 * w_sims[idx] + 0.25 * c_sims[idx] + 0.15 * overlap + title_boost)
        if score >= min_score:
            scored.append({
                "chunk_id": r["chunk_id"],
                "document_id": r["document_id"],
                "title": r["title"],
                "doc_type": r["doc_type"],
                "category": r["category"],
                "language": r["language"],
                "allowed_roles": r["allowed_roles"],
                "chunk_text": r["chunk_text"],
                "score": round(score, 4),
            })

    scored.sort(key=lambda x: x["score"], reverse=True)
    # Deduplicate same document if many chunks appear, keeping top diverse results while allowing up to 2 chunks per doc
    out: List[Dict[str, Any]] = []
    per_doc: Dict[int, int] = {}
    for item in scored:
        did = item["document_id"]
        if per_doc.get(did, 0) >= 2:
            continue
        per_doc[did] = per_doc.get(did, 0) + 1
        out.append(item)
        if len(out) >= top_k:
            break
    return out


DEFAULT_KB_SEED = [
    {
        "title": "ClaimGuard Platform Overview & Policy Types",
        "doc_type": "app_info",
        "category": "Platform Guide",
        "allowed_roles": "all",
        "language": "bilingual",
        "tags": "claimguard,overview,policies,life,health,vehicle,property,coverage",
        "content": (
            "ClaimGuard is an Intelligent Insurance Claim Analysis and Fraud Risk Prediction platform. "
            "It supports four policy types: Life, Health, Vehicle, and Property. "
            "For Life insurance, the sum assured is paid to the nominee upon a valid claim and does not maintain a running remaining balance. "
            "For Health, Vehicle, and Property policies, remaining coverage equals coverage_amount minus approved claim amounts. "
            "Insurance companies carry one of three verification statuses: Verified, Verification Required, or Unverified.\n\n"
            "தமிழ் சுருக்கம்: ClaimGuard என்பது குடும்பக் காப்பீட்டு பாலிசிகள், பிரீமியம் கட்டணங்கள் மற்றும் கோரிக்கைகளை (Claims) நிர்வகிக்கும் தளமாகும். "
            "இதில் Life, Health, Vehicle மற்றும் Property ஆகிய 4 வகையான பாலிசிகள் உள்ளன."
        ),
    },
    {
        "title": "How to Submit a Claim and Use Live Bill OCR",
        "doc_type": "faq",
        "category": "Claims",
        "allowed_roles": "user,admin",
        "language": "en",
        "tags": "claim,submit,ocr,bill,pdf,jpg,png,upload,duplicate",
        "question": "How do I submit an insurance claim and how does OCR bill reading work?",
        "answer": (
            "To submit a claim: open 'My Claims', click 'Submit a claim', select your active policy, enter the claim amount, incident date, and reason, and optionally attach a supporting bill (PDF, JPG, or PNG). "
            "When you upload a bill, ClaimGuard's live RapidOCR engine reads the document automatically, pre-fills detected bill amounts and dates, and cross-checks the policy number and member name. "
            "Claims must have an incident date within the policy start and end dates and cannot exceed available coverage."
        ),
    },
    {
        "title": "Premium Payments, Instalments & Expiry Reminders",
        "doc_type": "faq",
        "category": "Payments",
        "allowed_roles": "user,admin",
        "language": "en",
        "tags": "premium,payment,overdue,due soon,instalment,monthly,quarterly,yearly,reminder",
        "question": "How are premium payment due dates and statuses calculated?",
        "answer": (
            "Policies support Monthly, Quarterly, Half-yearly, and Yearly premium frequencies. "
            "Each payment settles the oldest unpaid instalment starting from the policy start date. "
            "Status is 'Overdue' if the next instalment date has passed, 'Due soon' if it falls within the configured reminder window (default 7 days), 'Up to date' if current, and 'Paid up' or 'Completed' once all instalments are settled. "
            "ClaimGuard automatically sends policy expiry and premium due reminders via in-app Notifications and email."
        ),
    },
    {
        "title": "Reviewer Claim Workflow & AI Fraud Risk Scoring Rules",
        "doc_type": "policy_guide",
        "category": "Claims Review",
        "allowed_roles": "reviewer,admin",
        "language": "en",
        "tags": "reviewer,fraud,risk score,high risk,approve,reject,ocr mismatch,under review",
        "content": (
            "Reviewers and Administrators review submitted claims on the Claims Review page, sorted by highest AI fraud risk score first. "
            "The ML engine (RandomForest + IsolationForest) produces a risk score from 0 to 100 categorized as Low, Medium, or High risk, along with clear human-readable reasons and OCR mismatch checks. "
            "Decision rules: (1) Reviewers cannot review their own claims. (2) Approving a High-risk claim requires a detailed reviewer note meeting the configured minimum character length (default 10 characters). "
            "(3) Rejecting any claim requires a reviewer note (min 5 characters) AND specifying whether the rejection is due to suspected fraud (fraud_label=true) or another policy reason (fraud_label=false), which feeds future ML training. "
            "(4) Approving a claim cannot exceed remaining policy coverage."
        ),
    },
    {
        "title": "Admin Responsibilities, System Settings & ML Model Lifecycle",
        "doc_type": "policy_guide",
        "category": "Administration",
        "allowed_roles": "admin",
        "language": "bilingual",
        "tags": "admin,responsibilities,users,roles,companies,ml model,settings,audit,chatbot",
        "content": (
            "Administrators have full oversight across ClaimGuard: "
            "1. Users & Roles: manage accounts across user, reviewer, and admin roles, activate/deactivate accounts. "
            "2. Companies: add insurers and verify registration numbers/websites (Verified, Verification Required, Unverified). "
            "3. Families & Policies: oversee customer family profiles and policies, download family/overview PDF reports. "
            "4. ML Model: monitor active model versions, import datasets, train candidate models from reviewer fraud labels, simulate what-if scores, and activate/rollback versions. "
            "5. System Settings & Audit Log: configure risk thresholds, OCR, upload size limits, reminders, SMTP email, login branding, AI Chatbot providers/keys, Knowledge Base RAG, and inspect the audit trail.\n\n"
            "தமிழ்: நிர்வாகி (Admin) பயனர்கள், காப்பீட்டு நிறுவனங்கள், கொள்கைகள், ML மோசடி மாதிரி, தணிக்கை பதிவுகள் (Audit Logs), AI சாட்போட் அமைப்புகள் மற்றும் அறிவுத் தளத்தை (Knowledge Base) முழுமையாக நிர்வகிக்க முடியும்."
        ),
    },
]


def ensure_kb_seeded():
    """Seed starter Knowledge Base items once if table is completely empty."""
    row = query("SELECT COUNT(*) AS n FROM chatbot_kb_documents", one=True)
    if row and int(row["n"]) > 0:
        return 0
    return seed_default_kb(skip_existing_titles=True)


def seed_default_kb(skip_existing_titles: bool = True, user_id: Optional[int] = None) -> int:
    existing = {r["title"] for r in (query("SELECT title FROM chatbot_kb_documents") or [])} if skip_existing_titles else set()
    added = 0
    for item in DEFAULT_KB_SEED:
        if item["title"] in existing:
            continue
        content = item.get("content") or f"Q: {item.get('question', '')}\nA: {item.get('answer', '')}"
        create_kb_entry(
            title=item["title"],
            doc_type=item["doc_type"],
            category=item["category"],
            content=content,
            allowed_roles=item["allowed_roles"],
            language=item["language"],
            tags=item.get("tags"),
            question=item.get("question"),
            answer=item.get("answer"),
            user_id=user_id,
        )
        added += 1
    return added
