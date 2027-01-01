"""Trip reminders, sent as browser notifications once a day.

Browsers receive these through their maker's push service (Google, Mozilla,
Apple or Microsoft), which is free and needs no account: the site signs each
message with its own key and encrypts it for that one browser.
"""

import base64
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from typing import Annotated
from urllib.parse import urlparse

from pydantic import AfterValidator, BaseModel, StringConstraints

from config.logging_config import get_logger

logger = get_logger(__name__)

INDIA = timezone(timedelta(hours=5, minutes=30))
KEEP_TRYING_SECONDS = 12 * 3600

_PUSH_HOSTS = ("fcm.googleapis.com", "push.services.mozilla.com",
               "push.apple.com", "notify.windows.com")


def _push_service(url):
    """Only real push services: we will be sending requests to this address."""
    try:
        parts = urlparse(url)
        ok = (parts.scheme == "https" and parts.port in (None, 443)
              and not parts.username and not parts.password
              and any(parts.hostname == host or parts.hostname.endswith("." + host)
                      for host in _PUSH_HOSTS))
    except (ValueError, AttributeError):
        ok = False
    if not ok:
        raise ValueError("Not a push service we know")
    return url


class Keys(BaseModel):
    p256dh: Annotated[str, StringConstraints(pattern="^[A-Za-z0-9_-]{87}=?$")]
    auth: Annotated[str, StringConstraints(pattern="^[A-Za-z0-9_-]{22}(==)?$")]


class Subscription(BaseModel):
    """What PushSubscription.toJSON() gives in the browser."""
    endpoint: Annotated[
        str, StringConstraints(max_length=1000), AfterValidator(_push_service)]
    keys: Keys


def _b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def new_key():
    from cryptography.hazmat.primitives.asymmetric import ec

    number = ec.generate_private_key(ec.SECP256R1()).private_numbers()
    return _b64url(number.private_value.to_bytes(32, "big"))


def public_key(private_key):
    """What a browser needs to subscribe to us."""
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.serialization import (
        Encoding, PublicFormat)

    number = int.from_bytes(base64.urlsafe_b64decode(private_key + "="), "big")
    key = ec.derive_private_key(number, ec.SECP256R1()).public_key()
    return _b64url(key.public_bytes(
        Encoding.X962, PublicFormat.UncompressedPoint))


def reminder_for(plan, today):
    """(title, text) for today, None for nothing, or False once it's over."""
    trip = plan.get("extracted_requirements") or {}
    days = plan.get("itinerary") or []
    try:
        leave = date.fromisoformat(trip.get("depart_date") or "")
    except (TypeError, ValueError):
        return False
    place = trip.get("destination") or "your trip"
    day = (today - leave).days
    if day >= max(len(days), 1):
        return False
    if day == -7:
        return (f"A week until {place}",
                "Check your passport, any visa you need and your packing list.")
    if day == -1:
        return (f"Tomorrow: {place}",
                "Finish packing, and check your flight times with the airline.")
    if day < 0 or not days:
        return None
    stops = [days[day].get(key) for key in (
        "morning_activity", "afternoon_activity")]
    return (f"Day {day + 1} in {place}",
            ". ".join(filter(None, stops)) or "Open your plan for today.")


def _send(device, message, key, site):
    """Returns "sent", "gone" if the browser no longer listens, or "failed"."""
    from pywebpush import WebPushException, webpush

    try:
        webpush(device, json.dumps(message), vapid_private_key=key,
                vapid_claims={"sub": site}, ttl=KEEP_TRYING_SECONDS, timeout=10)
        return "sent"
    except WebPushException as exc:
        status = getattr(exc.response, "status_code", None)
        if status in (404, 410):
            return "gone"
        # Not the address: it lets anyone holding it reach that browser.
        logger.warning("Push service refused a reminder: %s", status)
    except Exception as exc:
        logger.warning("Could not send a reminder: %s", type(exc).__name__)
    return "failed"


def send_reminders(trips, site, today=None, send=_send):
    """Remind everyone who asked about trips that are close or under way."""
    store = trips.reminders
    today = today or datetime.now(INDIA).date()
    key = store.signing_key(new_key)
    jobs = []
    for trip_id, user_id in store.waiting(today.isoformat()):
        plan = trips.get_trip(trip_id)
        allowed = trips.can_join_in(trip_id, user_id)
        reminder = reminder_for(plan, today) if plan and allowed else False
        if reminder is False:
            store.turn_off(trip_id, user_id)
        elif reminder and store.claim(trip_id, user_id, today.isoformat()):
            title, text = reminder
            message = {"title": title, "body": text[:300],
                       "url": f"/trip/{trip_id}"}
            jobs += [(device, message) for device in store.devices(user_id)]

    counts = {"sent": 0, "gone": 0, "failed": 0}
    with ThreadPoolExecutor(8) as pool:
        results = pool.map(lambda job: send(*job, key, site), jobs)
        for (device, _), result in zip(jobs, results):
            counts[result] += 1
            if result == "gone":
                store.forget_device(device["endpoint"])
    return counts
