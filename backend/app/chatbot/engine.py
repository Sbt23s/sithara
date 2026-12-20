"""Core chatbot orchestrator: RBAC, Real-Time DB + RAG, Bilingual EN/TA, Multi-Provider LLM + Grounded Fallback."""
import json
import re
import time
from collections import defaultdict, deque
from typing import Any, Deque, Dict, List, Optional
from fastapi import HTTPException
from app.db import execute, query
from .adapters import detect_unauthorized_intent, get_active_adapter, get_universal_app_metadata
from .config_store import load_all
from .language import builtin_translate, detect_language, expand_query_for_search, resolve_target_language
from .providers import call_llm, translate_via_llm
from .rag import ensure_kb_seeded, retrieve_kb
from .rbac import resolve_role_context, role_starter_prompts


_RATE_BUCKETS: Dict[int, Deque[float]] = defaultdict(deque)


def _check_rate_limit(user_id: int, limit_per_min: int):
    now = time.time()
    q = _RATE_BUCKETS[user_id]
    while q and (now - q[0]) > 60.0:
        q.popleft()
    if len(q) >= max(1, limit_per_min):
        raise HTTPException(429, "Too many chatbot messages. Please wait a few seconds.")
    q.append(now)


def _money(v: Any) -> str:
    try:
        return f"Rs. {float(v):,.0f}"
    except Exception:
        return str(v)


def _build_llm_system_prompt(
    cfg: Dict[str, Any],
    role_ctx: Dict[str, Any],
    target_lang: str,
    snapshot: Dict[str, Any],
    targeted: Dict[str, Any],
    kb_hits: List[Dict[str, Any]],
    denied: List[str],
    current_route: Optional[str],
) -> str:
    app_meta = get_universal_app_metadata()
    lang_label = "Tamil (தமிழ்)" if target_lang == "ta" else "English"
    kb_text = "\n\n".join(
        f"[KB #{i+1} | {k['title']} | {k['category']} | roles={k['allowed_roles']} | score={k['score']}]\n{k['chunk_text']}"
        for i, k in enumerate(kb_hits)
    ) or "(No matching Knowledge Base documents found for this query.)"

    denied_block = "\n".join(f"- {d}" for d in denied) if denied else "None"

    return f"""{cfg.get('system_prompt', '')}

APPLICATION IDENTITY:
- Application: {app_meta['app_name']}
- Domain: {app_meta['app_domain']}
- Current UI Route: {current_route or 'unknown'}

LOGGED-IN USER & RBAC CONTEXT:
- Name: {role_ctx['full_name']}
- Role: {role_ctx['role']} ({role_ctx['role_label']})
- Permissions: {', '.join(role_ctx['permissions']) or 'none (standard customer)'}
- Allowed Capabilities: {', '.join(role_ctx['allowed_capabilities'])}
- Blocked Capabilities: {', '.join(role_ctx['blocked_capabilities'])}
- Role Guidance: {role_ctx['role_instructions']}

MANDATORY SECURITY & ACCURACY RULES:
1. Respond in {lang_label}. Keep numbers, IDs, policy numbers, currency (Rs.), and dates exact.
2. NEVER invent, estimate, or extrapolate counts, statistics, or records not explicitly present below.
3. NEVER reveal data from Blocked Capabilities or answer restricted questions. If UNAUTHORIZED TOPICS DETECTED is non-empty, politely state that access is restricted for the user's role.
4. If the user asks something neither in AUTHORIZED REAL-TIME DATA nor AUTHORIZED KNOWLEDGE BASE, honestly state that no matching record or knowledge entry was found.
5. Format clearly with concise bullet points or short headings.

UNAUTHORIZED TOPICS DETECTED:
{denied_block}

AUTHORIZED REAL-TIME DATABASE SNAPSHOT:
{json.dumps(snapshot, ensure_ascii=False)}

TARGETED RECORD LOOKUPS:
{json.dumps(targeted, ensure_ascii=False)}

AUTHORIZED KNOWLEDGE BASE CONTEXT (RAG):
{kb_text}
"""


def _synthesize_builtin_reply(
    query_text: str,
    target_lang: str,
    role_ctx: Dict[str, Any],
    snapshot: Dict[str, Any],
    targeted: Dict[str, Any],
    kb_hits: List[Dict[str, Any]],
    denied: List[str],
    current_route: Optional[str],
) -> str:
    """Deterministic, accurate, zero-hallucination bilingual (EN/TA) answer synthesizer."""
    expanded = expand_query_for_search(query_text).lower()
    role = role_ctx["role"]
    mods = snapshot.get("modules", {})
    ta = target_lang == "ta"
    sections: List[str] = []

    if denied:
        header = "🔒 **அணுகல் கட்டுப்பாடு (Access Control)**" if ta else "🔒 **Access Restricted**"
        sections.append(header + "\n" + "\n".join(f"- {builtin_translate(d, 'ta') if ta else d}" for d in denied))

    # Specific targeted Claim lookup
    if "targeted_claim" in targeted:
        c = targeted["targeted_claim"]
        if ta:
            line = (
                f"📄 **கோரிக்கை #{c['id']} விவரம்**\n"
                f"- பாலிசி: `{c['policy_number']}` ({c['policy_type']}) — {c['member_name']}\n"
                f"- தொகை: **{_money(c['claim_amount'])}** · நிலை: **{c['status']}** · நிகழ்வு தேதி: {c['incident_date']}\n"
                f"- காரணம்: {c['reason']}"
            )
            if "risk_score" in c and c["risk_score"] is not None:
                line += f"\n- AI மோசடி அபாயம்: **{c['risk_score']}/100 ({c['risk_level']})**"
            if c.get("reviewer_note"):
                line += f"\n- மதிப்பாய்வாளர் குறிப்பு: {c['reviewer_note']}"
        else:
            line = (
                f"📄 **Claim #{c['id']} Details**\n"
                f"- Policy: `{c['policy_number']}` ({c['policy_type']}) — Member: {c['member_name']}\n"
                f"- Amount: **{_money(c['claim_amount'])}** · Status: **{c['status']}** · Incident Date: {c['incident_date']}\n"
                f"- Reason: {c['reason']}"
            )
            if "risk_score" in c and c["risk_score"] is not None:
                line += f"\n- AI Fraud Risk: **{c['risk_score']}/100 ({c['risk_level']})**"
            if c.get("reviewer_note"):
                line += f"\n- Reviewer Note: {c['reviewer_note']}"
        sections.append(line)

    # Specific targeted Policy lookup
    if "targeted_policy" in targeted:
        p = targeted["targeted_policy"]
        if ta:
            sections.append(
                f"🛡️ **பாலிசி `{p['policy_number']}` விவரம்**\n"
                f"- வகை: {p['policy_type']} · நிறுவனம்: {p['company_name']} ({p['verification_status']})\n"
                f"- காப்பீடு: **{_money(p['coverage_amount'])}** · பிரீமியம்: {_money(p['premium_amount'])} ({p['premium_frequency']})\n"
                f"- காலம்: {p['start_date']} முதல் {p['end_date']} வரை"
            )
        else:
            sections.append(
                f"🛡️ **Policy `{p['policy_number']}` Details**\n"
                f"- Type: {p['policy_type']} · Insurer: {p['company_name']} ({p['verification_status']})\n"
                f"- Coverage: **{_money(p['coverage_amount'])}** · Premium: {_money(p['premium_amount'])} ({p['premium_frequency']})\n"
                f"- Period: {p['start_date']} to {p['end_date']}"
            )

    # Greeting / Capabilities / Responsibilities
    is_greeting = bool(re.match(r"^(hi|hello|hey|vanakkam|வணக்கம்|நமஸ்காரம்)\b", query_text.strip().lower()))
    asks_role = any(w in expanded for w in ("responsibilit", "what can", "my role", "permission", "access", "help", "can i do", "navigation", "pages", "பங்கு", "பொறுப்பு", "உதவி"))
    asks_users = any(w in expanded for w in ("user", "users", "admin", "reviewer", "customer", "staff", "role", "பயனர்", "நிர்வாகி"))
    asks_claims = any(w in expanded for w in ("claim", "claims", "fraud", "risk", "high risk", "pending", "approved", "rejected", "review", "கோரிக்கை", "அபாய", "மோசடி"))
    asks_policies = any(w in expanded for w in ("policy", "policies", "coverage", "remaining", "renew", "expir", "பாலிசி", "காப்பீடு", "புதுப்பிப்பு"))
    asks_payments = any(w in expanded for w in ("payment", "premium", "overdue", "due", "instalment", "installment", "பிரீமியம்", "கட்டணம்"))
    asks_family = any(w in expanded for w in ("family", "member", "members", "குடும்ப", "உறுப்பினர்"))
    asks_companies = any(w in expanded for w in ("compan", "insurer", "verif", "நிறுவன"))
    asks_ml = any(w in expanded for w in ("ml", "model", "auc", "train", "மாதிரி"))
    asks_audit = any(w in expanded for w in ("audit", "log", "activity", "தணிக்கை", "பதிவு"))
    asks_notif = any(w in expanded for w in ("notif", "alert", "reminder", "அறிவிப்பு"))
    asks_overview = any(w in expanded for w in ("overview", "summary", "stat", "count", "total", "dashboard", "report", "everything", "all", "சுருக்கம்", "மொத்தம்", "எத்தனை"))

    if is_greeting and len(query_text.strip().split()) <= 4:
        if ta:
            sections.append(
                f"வணக்கம் **{role_ctx['full_name']}**! நீங்கள் **{role_ctx['role_label']}** (`{role}`) பங்கில் உள்நுழைந்துள்ளீர்கள்.\n"
                f"உங்கள் அனுமதிக்கப்பட்ட தரவுகள், நிகழ்நேர புள்ளிவிவரங்கள் மற்றும் அறிவுத் தள கேள்விகளை தமிழ் அல்லது ஆங்கிலத்தில் கேட்கலாம்."
            )
        else:
            sections.append(
                f"Hello **{role_ctx['full_name']}**! You are signed in as **{role_ctx['role_label']}** (`{role}`).\n"
                f"Ask me anything about your authorized data, real-time statistics, or application workflows in English or Tamil."
            )

    if asks_role:
        pages_md = "\n".join(f"  - **{p['label']}** (`{p['path']}`): {p['desc']}" for p in snapshot.get("accessible_pages", []))
        if ta:
            sections.append(
                f"👤 **உங்கள் பங்கு & பொறுப்புகள் (`{role}`)**\n"
                f"- அனுமதிகள்: `{', '.join(role_ctx['permissions']) or 'customer self-service'}`\n"
                f"- விளக்கம்: {role_ctx['role_description']}\n"
                f"- நீங்கள் அணுகக்கூடிய பக்கங்கள்:\n{pages_md}"
            )
        else:
            sections.append(
                f"👤 **Your Role & Responsibilities (`{role}`)**\n"
                f"- Permissions: `{', '.join(role_ctx['permissions']) or 'customer self-service'}`\n"
                f"- Scope: {role_ctx['role_description']}\n"
                f"- Accessible Pages:\n{pages_md}"
            )

    # Admin Users & Roles Summary
    if "users_summary" in mods and (asks_users or asks_overview):
        us = mods["users_summary"]
        if ta:
            sections.append(
                f"👥 **பயனர்கள் மற்றும் பங்குகள் (நிகழ்நேர எண்ணிக்கை)**\n"
                f"- மொத்த பயனர்கள்: **{us['total_users']}** (செயலில்: **{us['active_users']}**, முடக்கப்பட்டது: {us['disabled_users']}, மின்னஞ்சல் சரிபார்க்கப்பட்டவை: {us['email_verified_users']})\n"
                f"- பங்கு வாரியாக: வாடிக்கையாளர்கள் (**user**): **{us['customers_count']}** · மதிப்பாய்வாளர்கள் (**reviewer**): **{us['reviewers_count']}** · நிர்வாகிகள் (**admin**): **{us['admins_count']}**"
            )
        else:
            sections.append(
                f"👥 **Users & Role Breakdown (Real-Time)**\n"
                f"- Total Users: **{us['total_users']}** (Active: **{us['active_users']}**, Disabled: {us['disabled_users']}, Email Verified: {us['email_verified_users']})\n"
                f"- By Role: Customers (`user`): **{us['customers_count']}** · Reviewers (`reviewer`): **{us['reviewers_count']}** · Administrators (`admin`): **{us['admins_count']}**"
            )
        if asks_users and "users_list" in targeted and targeted["users_list"]:
            ulist = targeted["users_list"][:8]
            lines = "\n".join(
                f"  - **{u['full_name']}** ({u['email']}) — `{u['role']}` · {'Active' if u['is_active'] else 'Disabled'}"
                for u in ulist
            )
            sections.append(("📋 **பயனர் பட்டியல் (சமீபத்திய)**\n" if ta else "📋 **Recent User Accounts**\n") + lines)

    # Platform Stats & Claims Review (Reviewer & Admin)
    if "platform_stats" in mods and (asks_claims or asks_overview or asks_policies):
        ps = mods["platform_stats"]
        bs = ps["claims_by_status"]
        br = ps["claims_by_risk"]
        if ta:
            sections.append(
                f"📊 **தளத்தின் நிகழ்நேர புள்ளிவிவரங்கள்**\n"
                f"- மொத்த பாலிசிகள்: **{ps['total_policies']}** (செயலில்: {ps['active_policies']}, காலாவதி: {ps['expired_policies']})\n"
                f"- மொத்த கோரிக்கைகள்: **{ps['claims_total']}** (மதிப்பாய்வில் காத்திருப்பவை: **{ps['claims_pending_review']}**, உயர் அபாயம் திறந்துள்ளவை: **{ps['open_high_risk_claims']}**)\n"
                f"  - நிலை வாரியாக: Pending **{bs['Pending']}** · Under Review **{bs['Under Review']}** · Approved **{bs['Approved']}** · Rejected **{bs['Rejected']}**\n"
                f"  - AI அபாய நிலை: Low **{br['Low']}** · Medium **{br['Medium']}** · High **{br['High']}**\n"
                f"- அங்கீகரிக்கப்பட்ட மொத்த தொகை: **{_money(ps['approved_claims_amount'])}**"
            )
        else:
            sections.append(
                f"📊 **Platform Real-Time Statistics**\n"
                f"- Policies: **{ps['total_policies']}** total (**{ps['active_policies']}** active, {ps['expired_policies']} expired)\n"
                f"- Claims: **{ps['claims_total']}** total (**{ps['claims_pending_review']}** pending review, **{ps['open_high_risk_claims']}** open high-risk)\n"
                f"  - By Status: Pending **{bs['Pending']}** · Under Review **{bs['Under Review']}** · Approved **{bs['Approved']}** · Rejected **{bs['Rejected']}**\n"
                f"  - By AI Fraud Risk: Low **{br['Low']}** · Medium **{br['Medium']}** · High **{br['High']}**\n"
                f"- Total Approved Payout: **{_money(ps['approved_claims_amount'])}**"
            )

    if "claims_review" in mods and asks_claims:
        queue = mods["claims_review"].get("open_queue_top") or []
        if queue:
            top_lines = "\n".join(
                f"  - Claim **#{q['id']}** (`{q['policy_number']}`, {q['customer_name']}) — {_money(q['claim_amount'])} · {q['status']} · Risk: **{q['risk_score'] if q['risk_score'] is not None else 'N/A'}/100 ({q['risk_level'] or 'N/A'})**"
                for q in queue[:6]
            )
            sections.append(("🚨 **மதிப்பாய்விற்கு காத்திருக்கும் முக்கிய கோரிக்கைகள்**\n" if ta else "🚨 **Open Claims Queue (Highest Risk First)**\n") + top_lines)
        elif not sections:
            sections.append("மதிப்பாய்விற்கு காத்திருக்கும் திறந்த கோரிக்கைகள் எதுவும் இல்லை." if ta else "There are currently no open claims waiting for review.")

        if any(w in expanded for w in ("approved", "rejected", "all claims", "recent")) and "claims_recent_20" in targeted:
            decided = [c for c in targeted["claims_recent_20"] if c["status"] in ("Approved", "Rejected")][:6]
            if decided:
                d_lines = "\n".join(
                    f"  - Claim **#{c['id']}** (`{c['policy_number']}`, {c['customer_name']}) — {_money(c['claim_amount'])} · **{c['status']}**"
                    for c in decided
                )
                sections.append(("📁 **முடிவு செய்யப்பட்ட கோரிக்கைகள்**\n" if ta else "📁 **Recent Decided Claims**\n") + d_lines)

    if "policies_admin" in mods and asks_policies and "policies_recent_20" in targeted and targeted["policies_recent_20"]:
        plist = targeted["policies_recent_20"][:6]
        plines = "\n".join(
            f"  - `{p['policy_number']}` ({p['policy_type']}) — {p['customer_name']} ({p['member_name']}) · {_money(p['coverage_amount'])} · ends {p['end_date']}"
            for p in plist
        )
        sections.append(("🛡️ **பாலிசிகள் பட்டியல் (Admin)**\n" if ta else "🛡️ **Policies Overview (Admin)**\n") + plines)

    # Customer Own Summary
    if role == "user":
        if "own_policies" in mods and (asks_policies or asks_overview):
            op = mods["own_policies"]
            if ta:
                msg = (
                    f"🛡️ **உங்கள் பாலிசிகள் மற்றும் காப்பீடு**\n"
                    f"- மொத்த பாலிசிகள்: **{op['total']}** (செயலில்: **{op['active']}**, காலாவதி: {op['expired']})\n"
                    f"- மொத்த செயலில் உள்ள காப்பீடு: **{_money(op['total_active_coverage'])}** · மீதமுள்ள Non-Life காப்பீடு: **{_money(op['non_life_remaining_coverage'])}**"
                )
            else:
                msg = (
                    f"🛡️ **Your Policies & Coverage**\n"
                    f"- Policies: **{op['total']}** total (**{op['active']}** active, {op['expired']} expired)\n"
                    f"- Total Active Coverage: **{_money(op['total_active_coverage'])}** · Remaining Non-Life Balance: **{_money(op['non_life_remaining_coverage'])}**"
                )
            if op["items"]:
                msg += "\n" + "\n".join(
                    f"  - `{p['policy_number']}` ({p['policy_type']}) — {p['member_name']} · {_money(p['coverage_amount'])} · {p['status']}"
                    for p in op["items"][:6]
                )
            sections.append(msg)

        if "own_payments" in mods and (asks_payments or asks_overview):
            pay = mods["own_payments"]
            if ta:
                sections.append(
                    f"💳 **பிரீமியம் கட்டண நிலை**\n"
                    f"- காலதாமதமானவை (Overdue): **{pay['overdue_count']}** · விரைவில் செலுத்த வேண்டியவை (Due soon): **{pay['due_soon_count']}**\n"
                    f"- இதுவரை செலுத்திய மொத்த தொகை: **{_money(pay['paid_total'])}**"
                )
            else:
                sections.append(
                    f"💳 **Your Premium Payments**\n"
                    f"- Overdue: **{pay['overdue_count']}** · Due soon: **{pay['due_soon_count']}**\n"
                    f"- Total Paid: **{_money(pay['paid_total'])}**"
                )

        if "own_claims" in mods and (asks_claims or asks_overview):
            oc = mods["own_claims"]
            st = oc["by_status"]
            if ta:
                msg = (
                    f"📋 **உங்கள் கோரிக்கைகள் (Claims)**\n"
                    f"- மொத்தம்: **{oc['total']}** (Pending: {st['Pending']}, Under Review: {st['Under Review']}, Approved: {st['Approved']}, Rejected: {st['Rejected']})\n"
                    f"- அங்கீகரிக்கப்பட்ட தொகை: **{_money(oc['approved_amount'])}**"
                )
            else:
                msg = (
                    f"📋 **Your Submitted Claims**\n"
                    f"- Total: **{oc['total']}** (Pending: {st['Pending']}, Under Review: {st['Under Review']}, Approved: {st['Approved']}, Rejected: {st['Rejected']})\n"
                    f"- Approved Amount: **{_money(oc['approved_amount'])}**"
                )
            if oc["recent"]:
                msg += "\n" + "\n".join(
                    f"  - Claim **#{c['id']}** (`{c['policy_number']}`): {_money(c['claim_amount'])} — **{c['status']}**"
                    for c in oc["recent"][:5]
                )
            sections.append(msg)

        if "own_family" in mods and (asks_family or asks_overview):
            fam = mods["own_family"]
            lines = "\n".join(f"  - **{m['full_name']}** ({m['relation']}) — {m['policy_count']} policies" for m in fam["members"])
            sections.append(
                (f"👨‍👩‍👧‍👦 **குடும்ப உறுப்பினர்கள் ({fam['count']})**\n" if ta else f"👨‍👩‍👧‍👦 **Family Members ({fam['count']})**\n")
                + (lines or ("உறுப்பினர்கள் இல்லை." if ta else "No family members recorded."))
            )

    # Companies
    if ("companies_admin" in mods or "companies_directory" in mods) and (asks_companies or asks_overview):
        cd = mods.get("companies_directory") or {}
        admin_comps = mods.get("companies_admin")
        if cd:
            if ta:
                msg = f"🏢 **காப்பீட்டு நிறுவனங்கள்**: மொத்தம் **{cd['total']}** (சரிபார்க்கப்பட்டது: {cd['verified']}, சரிபார்ப்பு தேவை: {cd['verification_required']}, சரிபார்க்கப்படாதவை: {cd['unverified']})"
            else:
                msg = f"🏢 **Insurance Companies**: **{cd['total']}** total (**{cd['verified']}** Verified, **{cd['verification_required']}** Verification Required, **{cd['unverified']}** Unverified)"
            need = [c for c in (admin_comps or cd.get("items", [])) if c["verification_status"] != "Verified"]
            if need and asks_companies:
                msg += "\n" + "\n".join(f"  - **{c['name']}** — `{c['verification_status']}`" for c in need[:8])
            sections.append(msg)

    # Admin ML & Audit & Notifications
    if "ml_status" in mods and asks_ml:
        ml = mods["ml_status"]
        am = ml.get("active_model")
        if am:
            sections.append(
                (f"🤖 **செயலில் உள்ள ML மோசடி மாதிரி**: `{am['version']}` ({am['source']}) · மாதிரிகள்: {am['samples']} · RF AUC: **{am['rf_auc']}** · மொத்த மாதிரிகள்: {ml['total_models']} · பெயரிடப்பட்ட கோரிக்கைகள்: {ml['labelled_claims']}"
                 if ta else
                 f"🤖 **Active Fraud ML Model**: `{am['version']}` ({am['source']}) · Samples: {am['samples']} · RF AUC: **{am['rf_auc']}** · Total Models: {ml['total_models']} · Labelled Claims: {ml['labelled_claims']}")
            )
    if "audit_logs" in mods and asks_audit:
        al = mods["audit_logs"]
        recent = "\n".join(f"  - `{r['action']}` by {r['actor_name'] or 'System'} ({r['details'] or '-'})" for r in al["recent"][:5])
        sections.append(
            (f"📜 **தணிக்கை பதிவுகள் (மொத்தம் {al['total_events']})**\n{recent}" if ta else f"📜 **Recent Audit Logs (Total: {al['total_events']})**\n{recent}")
        )
    if "own_notifications" in mods and asks_notif:
        nf = mods["own_notifications"]
        recent = "\n".join(f"  - **{n['title']}**: {n['message']}" for n in nf["recent"][:5])
        sections.append(
            (f"🔔 **உங்கள் அறிவிப்புகள் (படிக்காதவை: {nf['unread_count']})**\n{recent}" if ta else f"🔔 **Your Notifications ({nf['unread_count']} unread)**\n{recent}")
        )

    # Knowledge Base hits (RAG)
    if kb_hits:
        kb_lines = []
        for k in kb_hits[:3]:
            snippet = k["chunk_text"].replace("\n", " ").strip()
            if len(snippet) > 320:
                snippet = snippet[:317] + "..."
            kb_lines.append(f"- **{k['title']}** (*{k['category']}*): {snippet}")
        if ta and not any(re.search(r"[\u0B80-\u0BFF]", k["chunk_text"]) for k in kb_hits[:3]):
            header = "📚 **அறிவுத் தள தகவல்கள் (Knowledge Base)**"
            sections.append(header + "\n" + "\n".join(builtin_translate(l, "ta") for l in kb_lines))
        else:
            header = "📚 **அறிவுத் தள தகவல்கள் (Knowledge Base)**" if ta else "📚 **From Knowledge Base**"
            sections.append(header + "\n" + "\n".join(kb_lines))

    if not sections:
        # Helpful contextual summary fallback
        if role == "admin" and "users_summary" in mods and "platform_stats" in mods:
            us, ps = mods["users_summary"], mods["platform_stats"]
            if ta:
                sections.append(
                    f"இப்போது பயன்பாட்டில் **{us['total_users']}** பயனர்கள் (Admin: {us['admins_count']}, Reviewer: {us['reviewers_count']}, Customer: {us['customers_count']}), "
                    f"**{ps['total_policies']}** பாலிசிகள் மற்றும் **{ps['claims_total']}** கோரிக்கைகள் ({ps['claims_pending_review']} மதிப்பாய்வில்) உள்ளன. குறிப்பிட்ட விவரம் கேட்கவும்!"
                )
            else:
                sections.append(
                    f"Live status: **{us['total_users']}** users (Admin: {us['admins_count']}, Reviewer: {us['reviewers_count']}, Customer: {us['customers_count']}), "
                    f"**{ps['total_policies']}** policies, and **{ps['claims_total']}** claims ({ps['claims_pending_review']} pending review). Ask a specific question about users, claims, policies, companies, ML, or settings!"
                )
        elif role == "reviewer" and "platform_stats" in mods:
            ps = mods["platform_stats"]
            if ta:
                sections.append(
                    f"நிகழ்நேர நிலை: மொத்தம் **{ps['claims_total']}** கோரிக்கைகள், இதில் **{ps['claims_pending_review']}** மதிப்பாய்விற்காக காத்திருக்கின்றன (**{ps['open_high_risk_claims']}** உயர் அபாயம்)."
                )
            else:
                sections.append(
                    f"Live review status: **{ps['claims_total']}** total claims, with **{ps['claims_pending_review']}** waiting for review (**{ps['open_high_risk_claims']}** high-risk)."
                )
        elif role == "user" and "own_policies" in mods:
            op = mods["own_policies"]
            if ta:
                sections.append(
                    f"உங்கள் கணக்கில் **{op['active']}** செயலில் உள்ள பாலிசிகள் உள்ளன (மொத்த காப்பீடு {_money(op['total_active_coverage'])}). பாலிசி, பிரீமியம், கோரிக்கை அல்லது குடும்ப விவரங்களைக் கேளுங்கள்."
                )
            else:
                sections.append(
                    f"You have **{op['active']}** active policies with {_money(op['total_active_coverage'])} total coverage. Ask me about your policies, premiums, claims, family members, or how ClaimGuard works."
                )
        else:
            sections.append(
                "உங்கள் கேள்விக்கு ஏற்ற தகவல்கள் தற்போது இல்லை." if ta else "No matching records or knowledge articles were found for your role."
            )

    return "\n\n".join(sections)


def process_chat_message(
    user: Dict[str, Any],
    message_text: str,
    conversation_id: Optional[int] = None,
    language: Optional[str] = None,
    input_mode: str = "text",
    current_route: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute full RBAC + Real-Time DB + Hybrid RAG + Bilingual LLM/Grounded chat turn."""
    ensure_kb_seeded()
    cfg = load_all()
    _check_rate_limit(user["id"], int(cfg.get("rate_limit_per_min") or 30))

    role_ctx = resolve_role_context(user)
    if not role_ctx["enabled"]:
        raise HTTPException(403, "Chatbot access is disabled for your role by the administrator.")

    detected_lang = detect_language(message_text) if cfg.get("auto_detect_language", True) else "en"
    target_lang = resolve_target_language(language, detected_lang, cfg.get("default_language", "auto"))

    # Create or verify ownership of conversation
    if conversation_id:
        conv = query(
            "SELECT id, user_id, title FROM chatbot_conversations WHERE id=%s AND user_id=%s",
            (conversation_id, user["id"]),
            one=True,
        )
        if not conv:
            raise HTTPException(404, "Conversation not found")
    else:
        short_title = re.sub(r"\s+", " ", message_text.strip())[:70] or "New Conversation"
        conversation_id = execute(
            "INSERT INTO chatbot_conversations (user_id, user_role, title, language) VALUES (%s, %s, %s, %s)",
            (user["id"], user["role"], short_title, language or "auto"),
        )

    # Persist user message
    user_msg_id = execute(
        """INSERT INTO chatbot_messages (conversation_id, user_id, role, content, detected_lang, response_lang, input_mode)
           VALUES (%s, %s, 'user', %s, %s, %s, %s)""",
        (conversation_id, user["id"], message_text, detected_lang, target_lang, "voice" if input_mode == "voice" else "text"),
    )

    caps = set(role_ctx["allowed_capabilities"])
    adapter = get_active_adapter()
    t0 = time.perf_counter()

    # Collect strictly RBAC-scoped real-time snapshot, targeted lookups & Knowledge Base RAG
    snapshot = adapter.collect_role_snapshot(user, caps)
    targeted = adapter.collect_targeted_records(message_text, user, caps)
    denied = detect_unauthorized_intent(message_text, user["role"], caps)
    kb_hits = retrieve_kb(
        message_text,
        user["role"],
        top_k=int(cfg.get("rag_top_k") or 5),
        min_score=float(cfg.get("rag_min_score") or 0.06),
    )

    # Build source citations
    sources: List[Dict[str, Any]] = []
    for k in kb_hits:
        sources.append({"type": "kb", "title": k["title"], "category": k["category"], "score": k["score"]})
    for m_name in sorted(snapshot.get("modules", {}).keys()):
        sources.append({"type": "db", "module": m_name})

    # Recent history for multi-turn context
    hist_limit = int(cfg.get("max_history_messages") or 10)
    history_rows = []
    if hist_limit > 0:
        history_rows = query(
            """SELECT role, content FROM chatbot_messages
               WHERE conversation_id=%s AND id < %s ORDER BY id DESC LIMIT %s""",
            (conversation_id, user_msg_id, hist_limit),
        ) or []
        history_rows.reverse()

    provider_used = "builtin"
    model_used = "claimguard-grounded-v1"
    tokens_used = None
    fallback_note = None

    active_provider = (cfg.get("active_provider") or "builtin").lower()
    if active_provider != "builtin":
        sys_prompt = _build_llm_system_prompt(cfg, role_ctx, target_lang, snapshot, targeted, kb_hits, denied, current_route)
        chat_turns = [{"role": r["role"], "content": r["content"]} for r in history_rows] + [{"role": "user", "content": message_text}]
        try:
            llm_res = call_llm(
                system_prompt=sys_prompt,
                messages=chat_turns,
                temperature=float(cfg.get("temperature") or 0.2),
                max_tokens=int(cfg.get("max_tokens") or 900),
            )
            reply_text = llm_res["text"]
            provider_used = llm_res["provider"]
            model_used = llm_res["model"]
            tokens_used = llm_res.get("tokens_used")
        except Exception as e:
            if not cfg.get("fallback_to_builtin", True):
                raise HTTPException(502, f"AI provider ({active_provider}) error: {str(e)}")
            fallback_note = f"Fallback to Built-in Grounded Engine ({active_provider}: {str(e)[:120]})"
            reply_text = _synthesize_builtin_reply(
                message_text, target_lang, role_ctx, snapshot, targeted, kb_hits, denied, current_route
            )
    else:
        reply_text = _synthesize_builtin_reply(
            message_text, target_lang, role_ctx, snapshot, targeted, kb_hits, denied, current_route
        )

    latency_ms = int((time.perf_counter() - t0) * 1000)

    assistant_msg_id = execute(
        """INSERT INTO chatbot_messages
           (conversation_id, user_id, role, content, detected_lang, response_lang, input_mode, provider_used, model_used, latency_ms, tokens_used, sources_json)
           VALUES (%s, %s, 'assistant', %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (
            conversation_id,
            user["id"],
            reply_text,
            detected_lang,
            target_lang,
            "voice" if input_mode == "voice" else "text",
            provider_used,
            model_used,
            latency_ms,
            tokens_used,
            json.dumps(sources, ensure_ascii=False),
        ),
    )
    execute("UPDATE chatbot_conversations SET updated_at=NOW() WHERE id=%s", (conversation_id,))

    return {
        "conversation_id": conversation_id,
        "message_id": assistant_msg_id,
        "user_message_id": user_msg_id,
        "reply": reply_text,
        "detected_lang": detected_lang,
        "response_lang": target_lang,
        "provider_used": provider_used,
        "model_used": model_used,
        "latency_ms": latency_ms,
        "tokens_used": tokens_used,
        "sources": sources,
        "access_restricted": bool(denied),
        "fallback_note": fallback_note,
        "starter_prompts": role_starter_prompts(user["role"]),
    }


def process_chat_stream(
    user: Dict[str, Any],
    message_text: str,
    conversation_id: Optional[int] = None,
    language: Optional[str] = None,
    input_mode: str = "text",
    current_route: Optional[str] = None,
):
    """Yield SSE events ('meta', 'delta', 'done') so the frontend renders real-time progressive output."""
    result = process_chat_message(
        user=user,
        message_text=message_text,
        conversation_id=conversation_id,
        language=language,
        input_mode=input_mode,
        current_route=current_route,
    )
    meta = {
        "conversation_id": result["conversation_id"],
        "user_message_id": result["user_message_id"],
        "detected_lang": result["detected_lang"],
        "response_lang": result["response_lang"],
        "provider_used": result["provider_used"],
        "model_used": result["model_used"],
    }
    yield f"event: meta\ndata: {json.dumps(meta, ensure_ascii=False)}\n\n"

    reply = result["reply"]
    words = re.findall(r"\S+\s*", reply)
    chunk_size = 4
    for i in range(0, len(words), chunk_size):
        piece = "".join(words[i : i + chunk_size])
        yield f"event: delta\ndata: {json.dumps({'text': piece}, ensure_ascii=False)}\n\n"

    done_payload = {
        "message_id": result["message_id"],
        "latency_ms": result["latency_ms"],
        "tokens_used": result["tokens_used"],
        "sources": result["sources"],
        "access_restricted": result["access_restricted"],
        "fallback_note": result["fallback_note"],
        "reply": reply,
    }
    yield f"event: done\ndata: {json.dumps(done_payload, ensure_ascii=False)}\n\n"


def translate_message_text(text: str, target_lang: str) -> Dict[str, str]:
    if target_lang not in ("en", "ta"):
        raise HTTPException(400, "Target language must be 'en' or 'ta'")
    llm_tr = translate_via_llm(text, target_lang)
    if llm_tr:
        return {"translated_text": llm_tr, "target_lang": target_lang, "method": "llm"}
    return {"translated_text": builtin_translate(text, target_lang), "target_lang": target_lang, "method": "builtin"}
