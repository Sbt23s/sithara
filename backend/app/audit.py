from .db import execute


def log_action(actor_id, action, target_type=None, target_id=None, details=None):
    """Write one line to the audit log: who did what to which record."""
    execute("""INSERT INTO audit_logs (actor_id, action, target_type, target_id, details)
               VALUES (%s,%s,%s,%s,%s)""",
            (actor_id, action, target_type, target_id, (details or "")[:500] or None))