"""Automatic language detection (English / Tamil) and bilingual translation utilities."""
import re
from typing import Dict, List, Optional

TAMIL_UNICODE_RE = re.compile(r"[\u0B80-\u0BFF]")

TANGLISH_CUES = {
    "vanakkam", "eppadi", "epdi", "ethanai", "ethana", "sollu", "sollunga", "enaku", "enakku",
    "iruku", "irukku", "irukka", "illa", "illai", "yen", "enna", "yaar", "enga", "evalavu",
    "evlo", "kaattu", "kattu", "thanga", "pathil", "tamil", "tamizh", "kudumbam", "panam",
    "kaappidu", "kappidu", "kattanam", "payanar", "payanargal",
}

# Tamil / Tanglish -> English expansion tokens for cross-lingual RAG & intent matching
TA_EN_MAP: Dict[str, str] = {
    "பாலிசி": "policy policies coverage",
    "பாலிசிகள்": "policies policy coverage",
    "காப்பீடு": "insurance policy coverage",
    "கோரிக்கை": "claim claims",
    "கோரிக்கைகள்": "claims claim",
    "உரிமைகோரல்": "claim claims",
    "குடும்பம்": "family member members",
    "குடும்ப": "family member",
    "உறுப்பினர்": "family member members",
    "உறுப்பினர்கள்": "family members",
    "பிரீமியம்": "premium payment installment",
    "கட்டணம்": "payment premium due overdue",
    "கட்டணங்கள்": "payments premium",
    "பணம்": "amount payment claim",
    "நிலுவை": "pending overdue due",
    "நிலுவையில்": "pending overdue waiting",
    "அங்கீகாரம்": "approved approve",
    "அங்கீகரிக்கப்பட்ட": "approved",
    "ஏற்கப்பட்டது": "approved",
    "நிராகரிக்கப்பட்டது": "rejected reject",
    "மதிப்பாய்வு": "review under review reviewer",
    "பயனர்": "user users account",
    "பயனர்கள்": "users total users role",
    "அட்மின்": "admin administrator settings",
    "நிர்வாகி": "admin administrator",
    "நிறுவனம்": "company companies insurer",
    "நிறுவனங்கள்": "companies insurance companies",
    "சரிபார்ப்பு": "verification verified unverified",
    "சரிபார்க்க": "verify verification",
    "அபாயம்": "risk fraud score",
    "அபாய": "risk fraud",
    "உயர்": "high",
    "குறைந்த": "low",
    "நடுத்தர": "medium",
    "மோசடி": "fraud risk score ml",
    "அறிக்கை": "report reports pdf",
    "அறிவிப்பு": "notification notifications reminder",
    "அறிவிப்புகள்": "notifications reminders",
    "தணிக்கை": "audit log logs",
    "பதிவு": "audit log record",
    "அமைப்பு": "settings configuration",
    "அமைப்புகள்": "settings configuration",
    "எத்தனை": "count total how many",
    "மொத்தம்": "total count summary",
    "விபரம்": "details summary info",
    "விவரம்": "details summary",
    "நிலை": "status",
    "காலாவதி": "expired expiry renewal",
    "புதுப்பிப்பு": "renewal expiry",
    "வணக்கம்": "hello greeting",
    "உதவி": "help guide",
    "பில்": "bill document ocr",
    "மாதிரி": "model ml",
    "பங்கு": "role permissions",
    "பொறுப்பு": "responsibilities role",
    "பொறுப்புகள்": "responsibilities permissions",
    "ஆவணம்": "document knowledge base",
    "எப்படி": "how workflow guide",
    "செயல்படுகிறது": "works workflow",
    # Tanglish
    "vanakkam": "hello greeting",
    "ethanai": "how many count",
    "ethana": "how many count",
    "epdi": "how works",
    "eppadi": "how works",
    "kudumbam": "family members",
    "kattanam": "payment premium",
    "payanargal": "users",
}

# English -> Tamil phrase dictionary for offline/fallback translation
EN_TA_PHRASES = [
    ("Total active coverage", "மொத்த செயலில் உள்ள காப்பீடு"),
    ("Remaining coverage", "மீதமுள்ள காப்பீடு"),
    ("Life sum assured", "ஆயுள் காப்பீட்டுத் தொகை"),
    ("Family members", "குடும்ப உறுப்பினர்கள்"),
    ("Insurance companies", "காப்பீட்டு நிறுவனங்கள்"),
    ("Insurance policies", "காப்பீட்டு பாலிசிகள்"),
    ("Premium payments", "பிரீமியம் கட்டணங்கள்"),
    ("High risk", "உயர் அபாயம்"),
    ("Medium risk", "நடுத்தர அபாயம்"),
    ("Low risk", "குறைந்த அபாயம்"),
    ("Under Review", "மதிப்பாய்வில் உள்ளது"),
    ("Pending", "நிலுவையில்"),
    ("Approved", "அங்கீகரிக்கப்பட்டது"),
    ("Rejected", "நிராகரிக்கப்பட்டது"),
    ("Active", "செயலில்"),
    ("Expired", "காலாவதியானது"),
    ("Overdue", "காலதாமதமானது"),
    ("Due soon", "விரைவில் செலுத்த வேண்டியது"),
    ("Verified", "சரிபார்க்கப்பட்டது"),
    ("Verification Required", "சரிபார்ப்பு தேவை"),
    ("Unverified", "சரிபார்க்கப்படாதது"),
    ("Customers", "வாடிக்கையாளர்கள்"),
    ("Reviewers", "மதிப்பாய்வாளர்கள்"),
    ("Administrators", "நிர்வாகிகள்"),
    ("Audit Logs", "தணிக்கை பதிவுகள்"),
    ("ML Model", "இயந்திர கற்றல் மாதிரி"),
    ("Knowledge Base", "அறிவுத் தளம்"),
    ("Access denied", "அணுகல் மறுக்கப்பட்டது"),
    ("Not authorized", "அனுமதி இல்லை"),
    ("Summary", "சுருக்கம்"),
    ("Policies", "பாலிசிகள்"),
    ("Claims", "கோரிக்கைகள்"),
    ("Users", "பயனர்கள்"),
    ("Notifications", "அறிவிப்புகள்"),
]


def detect_language(text: str) -> str:
    """Detect whether text is Tamil ('ta') or English ('en')."""
    if not text:
        return "en"
    if TAMIL_UNICODE_RE.search(text):
        return "ta"
    tokens = set(re.findall(r"[a-zA-Z]+", text.lower()))
    if len(tokens & TANGLISH_CUES) >= 1 and not ({"what", "how", "show", "list", "many", "users", "claims", "policies"} <= tokens):
        # Require either >=2 Tanglish words or a strong standalone Tanglish word
        strong = {"vanakkam", "ethanai", "ethana", "sollunga", "enakku", "enaku", "kaattu", "kudumbam", "payanargal", "kattanam", "eppadi"}
        if (tokens & strong) or len(tokens & TANGLISH_CUES) >= 2:
            return "ta"
    return "en"


def resolve_target_language(requested_lang: Optional[str], detected_lang: str, default_lang: str = "auto") -> str:
    """Choose output language ('en' or 'ta')."""
    req = (requested_lang or default_lang or "auto").lower()
    if req in ("en", "ta"):
        return req
    if default_lang in ("en", "ta") and req == "auto":
        # When UI is set to 'auto', always follow detected user language
        return detected_lang
    return detected_lang


def expand_query_for_search(query_text: str) -> str:
    """Expand Tamil/Tanglish terms with English equivalents so RAG and intent search work cross-lingually."""
    extra: List[str] = []
    lower = query_text.lower()
    for term, eng in TA_EN_MAP.items():
        if term in query_text or term in lower:
            extra.append(eng)
    if not extra:
        return query_text
    return f"{query_text} {' '.join(extra)}"


def builtin_translate(text: str, target_lang: str) -> str:
    """Deterministic private offline fallback translation preserving exact numbers and identifiers."""
    if not text:
        return text
    if target_lang == "ta":
        if detect_language(text) == "ta" and not re.search(r"[A-Za-z]{4,}", text):
            return text
        out = text
        for en, ta in EN_TA_PHRASES:
            out = re.sub(rf"\b{re.escape(en)}\b", ta, out, flags=re.IGNORECASE)
        return out
    else:
        out = text
        for en, ta in EN_TA_PHRASES:
            out = out.replace(ta, en)
        for ta_word, en_words in TA_EN_MAP.items():
            if TAMIL_UNICODE_RE.search(ta_word) and ta_word in out:
                out = out.replace(ta_word, en_words.split()[0])
        return out
