"""What the admin page shows: numbers only, never who or what trip."""

import os
import time
from statistics import median

from config import cloudflare
from memory.photo_store import MAX_TOTAL_BYTES

# Neon's free plan.
DATABASE_LIMIT = 1024 ** 3


def is_admin(user):
    """ADMIN_EMAILS lists who; Google has checked each address."""
    emails = {email.strip().lower()
              for email in (os.getenv("ADMIN_EMAILS") or "").split(",")}
    return bool(user and user.email and user.email.lower() in emails)


def overview(db, service, trips, limits, monitor):
    now = time.time()
    line = service.store.unfinished()
    working = sum(run.lease_until >= now for run in line)
    runs = service.store.recent(now - 7 * 86400)
    took = [r["took"] for r in runs if r["status"] != "failed" and r["took"]]
    photos, photo_bytes = trips.photos.total()
    return {
        "stopped": limits.stopped(),
        "ai_limit": limits.daily_calls,
        "resets_at": limits.resets_at(),
        "days": limits.days(14),
        "models": monitor.models_today(),
        "backup": cloudflare.configured(),
        "queue": {"working": working, "waiting": len(line) - working,
                  "at_once": service.at_once},
        "plans": {
            "asked": len(runs),
            "failed": sum(r["status"] == "failed" for r in runs),
            "typical_seconds": round(median(took)) if took else None,
            "latest": runs[:10],
        },
        "problems": monitor.problems(),
        "people": db.query("SELECT COUNT(*) FROM users")[0][0],
        "trips": trips.count(),
        "storage": {
            "database": db.size(), "database_limit": DATABASE_LIMIT,
            "photos": photos, "photo_bytes": photo_bytes,
            "photo_limit": MAX_TOTAL_BYTES,
        },
    }
