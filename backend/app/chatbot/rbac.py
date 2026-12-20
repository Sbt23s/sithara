"""Role-Based Access Control (RBAC) capability resolver for the universal chatbot."""
from typing import Any, Dict, List, Set
from app.security import PERMISSIONS
from .config_store import DEFAULT_ROLE_POLICIES, get_setting


CAPABILITIES: Dict[str, Dict[str, Any]] = {
    "own_family": {"roles": {"user"}, "description": "Own family members"},
    "own_policies": {"roles": {"user"}, "description": "Own insurance policies & coverage"},
    "own_payments": {"roles": {"user"}, "description": "Own premium payment schedule & history"},
    "own_claims": {"roles": {"user"}, "description": "Own claims & statuses (excludes internal fraud risk scores)"},
    "own_notifications": {"roles": {"user", "reviewer", "admin"}, "description": "Own account notifications"},
    "companies_directory": {"roles": {"user", "reviewer", "admin"}, "description": "Insurance companies verification status"},
    "platform_stats": {"roles": {"reviewer", "admin"}, "permission": "reports:view", "description": "Application-wide claims & company statistics"},
    "claims_review": {"roles": {"reviewer", "admin"}, "permission": "claims:review", "description": "Platform claims review queue & claim details"},
    "claims_fraud": {"roles": {"reviewer", "admin"}, "permission": "claims:review", "description": "AI fraud risk scores, anomaly flags & OCR cross-check"},
    "companies_admin": {"roles": {"admin"}, "permission": "companies:manage", "description": "Company verification management & policy counts"},
    "users_summary": {"roles": {"admin"}, "permission": "users:manage", "description": "Total users, role counts & user directory"},
    "families_admin": {"roles": {"admin"}, "permission": "data:manage", "description": "Customer families & aggregate policy oversight"},
    "policies_admin": {"roles": {"admin"}, "permission": "data:manage", "description": "All policies across all customers"},
    "ml_status": {"roles": {"admin"}, "permission": "settings:manage", "description": "Fraud ML model versions, training status & metrics"},
    "audit_logs": {"roles": {"admin"}, "permission": "audit:view", "description": "System audit logs"},
    "settings_safe": {"roles": {"admin"}, "permission": "settings:manage", "description": "Non-secret runtime & chatbot settings"},
    "chatbot_analytics": {"roles": {"admin"}, "permission": "settings:manage", "description": "Chatbot usage & conversation analytics"},
    "navigation": {"roles": {"user", "reviewer", "admin"}, "description": "Authorized pages and workflows"},
}


def resolve_role_context(user: Dict[str, Any]) -> Dict[str, Any]:
    """Return exact allowed capabilities, blocked topics, role policy, and starter prompts for the user."""
    role = user.get("role", "user")
    perms: Set[str] = set(user.get("permissions") or PERMISSIONS.get(role, set()))
    policies = get_setting("role_policies_json") or DEFAULT_ROLE_POLICIES
    policy = policies.get(role) or DEFAULT_ROLE_POLICIES.get(role) or {
        "enabled": True,
        "label": role.title(),
        "description": "Authenticated user",
        "instructions": "",
        "allowed_modules": ["navigation", "own_notifications"],
    }

    configured_modules = set(policy.get("allowed_modules") or [])
    allowed: Set[str] = set()
    blocked: Set[str] = set()

    for cap, rule in CAPABILITIES.items():
        role_ok = role in rule["roles"]
        perm_ok = ("permission" not in rule) or (rule["permission"] in perms)
        policy_ok = (not configured_modules) or (cap in configured_modules)
        if role_ok and perm_ok and policy_ok:
            allowed.add(cap)
        else:
            blocked.add(cap)

    return {
        "user_id": user["id"],
        "full_name": user.get("full_name", ""),
        "email": user.get("email", ""),
        "role": role,
        "role_label": policy.get("label", role.title()),
        "enabled": bool(policy.get("enabled", True)),
        "permissions": sorted(perms),
        "allowed_capabilities": sorted(allowed),
        "blocked_capabilities": sorted(blocked),
        "role_description": policy.get("description", ""),
        "role_instructions": policy.get("instructions", ""),
    }


def kb_role_allowed(allowed_roles_str: str, user_role: str) -> bool:
    """Check whether a Knowledge Base document is visible to user_role."""
    raw = [r.strip().lower() for r in (allowed_roles_str or "all").split(",") if r.strip()]
    if not raw or "all" in raw:
        return True
    return user_role.lower() in raw


def role_starter_prompts(role: str) -> Dict[str, List[str]]:
    """Curated, accurate starter questions tailored to each role in English and Tamil."""
    if role == "admin":
        return {
            "en": [
                "Show total users by role, policies, and open high-risk claims.",
                "Which insurance companies are unverified or need verification?",
                "Summarize recent audit logs and active ML model metrics.",
                "What are my Admin responsibilities and configuration options?",
            ],
            "ta": [
                "பயனர்கள் எண்ணிக்கை (role வாரியாக), பாலிசிகள் மற்றும் உயர் அபாய கோரிக்கைகளை காட்டு.",
                "எந்த காப்பீட்டு நிறுவனங்கள் இன்னும் சரிபார்க்கப்படவில்லை?",
                "சமீபத்திய audit logs மற்றும் ML மாதிரி நிலையை சுருக்கமாக கூறு.",
                "நிர்வாகியின் (Admin) பொறுப்புகள் மற்றும் அமைப்புகள் என்ன?",
            ],
        }
    if role == "reviewer":
        return {
            "en": [
                "How many claims are pending review and how many are high-risk?",
                "List the top high-risk claims waiting for reviewer decision.",
                "What rules apply when approving or rejecting a high-risk claim?",
                "Show platform claims summary and company verification counts.",
            ],
            "ta": [
                "மதிப்பாய்வில் உள்ள கோரிக்கைகள் மற்றும் உயர் அபாய கோரிக்கைகள் எத்தனை?",
                "முடிவுக்காக காத்திருக்கும் முக்கிய உயர் அபாய கோரிக்கைகளை காட்டு.",
                "உயர் அபாய கோரிக்கையை ஏற்க அல்லது நிராகரிக்க என்ன விதிகள் உள்ளன?",
                "மொத்த கோரிக்கைகள் மற்றும் காப்பீட்டு நிறுவன நிலவரம் என்ன?",
            ],
        }
    return {
        "en": [
            "Summarize my active policies, remaining coverage, and renewals.",
            "Do I have any overdue or upcoming premium payments?",
            "What is the current status of my submitted claims?",
            "How does ClaimGuard OCR bill scanning and claim submission work?",
        ],
        "ta": [
            "என் செயலில் உள்ள பாலிசிகள் மற்றும் மீதமுள்ள காப்பீட்டுத் தொகையை காட்டு.",
            "எனக்கு நிலுவையில் உள்ள அல்லது வரவிருக்கும் பிரீமியம் கட்டணங்கள் உள்ளதா?",
            "நான் சமர்ப்பித்த கோரிக்கைகளின் தற்போதைய நிலை என்ன?",
            "பில் OCR ஸ்கேனிங் மற்றும் கோரிக்கை சமர்ப்பிப்பு எப்படி வேலை செய்கிறது?",
        ],
    }
