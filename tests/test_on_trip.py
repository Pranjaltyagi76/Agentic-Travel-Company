"""Photos and reminders: for the people going, within the free plans."""

import base64
import json
import os
from datetime import date, timedelta
from io import BytesIO

import pytest
from PIL import Image

import memory.photo_store as photo_store
from backend.reminders import (
    Subscription, new_key, public_key, reminder_for, send_reminders)
from tests.test_trip_edits import trip  # noqa: F401
from tests.test_trip_group import group_of, party  # noqa: F401


def picture(size=(2000, 1000), kind="JPEG", **save):
    out = BytesIO()
    Image.effect_noise(size, 60).convert("RGB").save(out, kind, **save)
    return out.getvalue()


def add(browser, url, data=None):
    return browser.post(f"{url}/photos", content=data or picture((60, 40)),
                        headers={"content-type": "image/jpeg"})


def test_photos_are_shrunk_and_lose_where_they_were_taken(client, trip):  # noqa: F811
    url = f"/api/trips/{trip[1]}"
    exif = Image.Exif()
    exif[0x010E] = "SECRET place"
    exif.get_ifd(0x8825)[1] = "N"
    exif[0x0112] = 6   # Held sideways.
    photos = add(client, url, picture(exif=exif)).json()["photos"]
    assert photos == [{"id": photos[0]["id"], "mine": True, "by": ""}]
    reply = client.get(f"{url}/photos/{photos[0]['id']}")
    assert reply.headers["content-type"] == "image/jpeg"
    assert reply.headers["cache-control"].startswith("private")
    image = Image.open(BytesIO(reply.content))
    assert image.size == (640, 1280)
    assert not image.getexif() and b"SECRET" not in reply.content
    assert client.get(f"/api/runs/{trip[0]}").json()["photos"] == photos
    for kind in ("PNG", "WEBP"):
        assert add(client, url, picture((50, 50), kind)).status_code == 201


def test_other_files_are_refused(client, trip, monkeypatch):  # noqa: F811
    url = f"/api/trips/{trip[1]}"
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>1</script></svg>'
    for data in (b"hello", svg, picture((60, 60))[:300],
                 picture((60, 60), "GIF")):
        assert add(client, url, data).status_code == 422
    monkeypatch.setattr("backend.photos.MAX_PIXELS", 100)
    assert add(client, url).status_code == 422
    assert add(client, url, b"x" * (4 * 1024 * 1024 + 1)).status_code == 413
    assert client.get(url).json()["photos"] == []


def test_photos_are_for_the_people_going(party, site):  # noqa: F811
    mine = add(party.asha, party.url).json()["photos"][0]["id"]
    photos = add(party.ravi, party.url).json()["photos"]
    his = photos[1]["id"]
    assert [(p["by"], p["mine"]) for p in photos] == [
        ("Asha", False), ("Ravi K", True)]
    for browser, status in ((site.browser(), 401), (site.browser("eve"), 404)):
        assert browser.get(party.url).json()["photos"] is None
        assert browser.get(f"{party.url}/photos/{mine}").status_code == status
        assert add(browser, party.url).status_code == status
    assert party.ravi.get(f"{party.url}/photos/{mine}").status_code == 200
    assert party.ravi.delete(f"{party.url}/photos/{mine}").status_code == 404
    left = party.asha.delete(f"{party.url}/photos/{his}").json()["photos"]
    assert [p["id"] for p in left] == [mine]


def test_photos_stay_within_the_free_plan(client, trip, monkeypatch):  # noqa: F811
    url = f"/api/trips/{trip[1]}"
    photo = f"{url}/photos/{add(client, url).json()['photos'][0]['id']}"
    monkeypatch.setattr(photo_store, "MAX_PER_TRIP", 1)
    assert add(client, url).status_code == 409
    monkeypatch.setattr(photo_store, "MAX_PER_TRIP", 9)
    monkeypatch.setattr(photo_store, "MAX_TOTAL_BYTES", 10)
    assert add(client, url).status_code == 507
    # One more can be looked at until today's reading is used up.
    monkeypatch.setattr(photo_store, "MAX_DAILY_BYTES", 10)
    assert client.get(photo).status_code == 200
    assert client.get(photo).status_code == 429


def device(name="one", host="fcm.googleapis.com"):
    return {"endpoint": f"https://{host}/send/{name}", "keys": {
        "p256dh": public_key(new_key()),
        "auth": base64.urlsafe_b64encode(os.urandom(16)).decode().rstrip("=")}}


@pytest.mark.parametrize("url", [
    "http://fcm.googleapis.com/x", "https://localhost/x", "https://evil.com/x",
    "https://evilfcm.googleapis.com.evil.com/x", "https://xpush.apple.com/x",
    "https://fcm.googleapis.com:8080/x", "https://a@fcm.googleapis.com/x",
    "https://169.254.169.254/", "nonsense"])
def test_reminders_only_go_to_real_push_services(url):
    with pytest.raises(ValueError):
        Subscription(**{**device(), "endpoint": url})
    for host in ("web.push.apple.com", "updates.push.services.mozilla.com"):
        Subscription(**device(host=host))


PLAN = {
    "extracted_requirements": {
        "destination": "Bali", "depart_date": "2027-03-10"},
    "itinerary": [{"day": 1, "morning_activity": "Land", "lunch": "Rice"},
                  {"day": 2, "afternoon_activity": "Temple"}, {"day": 3}]}


@pytest.mark.parametrize("day,expected", [
    ("2027-03-01", None), ("2027-03-03", "A week until Bali"),
    ("2027-03-05", None), ("2027-03-09", "Tomorrow: Bali"),
    ("2027-03-10", "Day 1 in Bali"), ("2027-03-12", "Day 3 in Bali"),
    ("2027-03-13", False)])
def test_what_is_said_when(day, expected):
    reminder = reminder_for(PLAN, date.fromisoformat(day))
    assert (reminder[0] if reminder else reminder) == expected


def test_a_day_of_the_trip_says_what_is_planned():
    assert reminder_for(PLAN, date(2027, 3, 11))[1] == "Temple"
    assert reminder_for(PLAN, date(2027, 3, 12))[1] == "Open your plan for today."
    assert reminder_for({"itinerary": [{}]}, date(2027, 3, 12)) is False


@pytest.fixture
def sent(site):
    """Send the day's reminders; returns what each browser got."""
    trips = site.trips

    def run(today, answers=None):
        got = []

        def send(to, message, key, url):
            got.append((to["endpoint"].rsplit("/")[-1], message["title"]))
            return (answers or {}).get(got[-1][0], "sent")

        send_reminders(trips, "https://site.example", today, send)
        return sorted(got)

    return run


def test_reminders_go_once_a_day_to_those_who_asked(party, site, sent):  # noqa: F811
    site.trips.change_plan(party.trip_id, lambda plan: {**plan, **PLAN})
    before, day1, day2 = (date(2027, 3, d) for d in (9, 10, 11))
    url = f"{party.url}/reminders"
    assert party.asha.get(party.url).json()["reminders"] is False
    for browser, name in ((party.asha, "a1"), (party.asha, "a2"),
                          (party.ravi, "r1")):
        assert browser.put(url, json=device(name)).json() == {"reminders": True}
    assert party.asha.get(party.url).json()["reminders"] is True

    everyone = [(name, "Tomorrow: Bali") for name in ("a1", "a2", "r1")]
    assert sent(before, {"a2": "gone"}) == everyone
    assert sent(before) == []

    # The browser that is gone is forgotten; someone who left gets nothing.
    party.ravi.delete(f"{party.url}/members/{party.ravi_id}")
    assert sent(day1) == [("a1", "Day 1 in Bali")]
    assert party.asha.delete(url).json() == {"reminders": False}
    assert sent(day2) == []


def test_a_browser_gets_only_its_last_users_reminders(party, site, sent):  # noqa: F811
    site.trips.change_plan(party.trip_id, lambda plan: {**plan, **PLAN})
    for browser in (party.asha, party.ravi):
        browser.put(f"{party.url}/reminders", json=device("shared"))
    assert len(sent(date(2027, 3, 9))) == 1


def test_reminders_end_with_the_trip(party, site, sent, db):  # noqa: F811
    site.trips.change_plan(party.trip_id, lambda plan: {**plan, **PLAN})
    party.asha.put(f"{party.url}/reminders", json=device())
    assert sent(date(2027, 4, 1)) == []
    assert db.query("SELECT COUNT(*) FROM trip_reminders") == [(0,)]


def test_strangers_cant_set_reminders(party, site):  # noqa: F811
    for browser, status in ((site.browser(), 401), (site.browser("eve"), 404)):
        assert browser.put(f"{party.url}/reminders",
                           json=device()).status_code == status
    assert site.browser().get("/api/push-key").status_code == 401


def test_the_key_never_changes_and_fits_a_browser(client):
    key = client.get("/api/push-key").json()["key"]
    assert client.get("/api/push-key").json()["key"] == key
    raw = base64.urlsafe_b64decode(key + "=")
    assert len(raw) == 65 and raw[0] == 4


def test_a_reminder_is_signed_and_can_be_read_by_its_browser(
        monkeypatch, party, site):  # noqa: F811
    """The real library, up to the request it would send."""
    import http_ece
    import requests
    from cryptography.hazmat.primitives.asymmetric import ec

    private = ec.generate_private_key(ec.SECP256R1())
    from cryptography.hazmat.primitives.serialization import (
        Encoding, PublicFormat)
    auth = os.urandom(16)
    to = device()
    to["keys"] = {
        "p256dh": base64.urlsafe_b64encode(private.public_key().public_bytes(
            Encoding.X962, PublicFormat.UncompressedPoint)).decode().rstrip("="),
        "auth": base64.urlsafe_b64encode(auth).decode().rstrip("=")}
    posted = []

    def post(*args, **kwargs):
        posted.append((args, kwargs))
        reply = requests.Response()
        reply.status_code = 201
        return reply

    monkeypatch.setattr(requests, "post", post)
    site.trips.change_plan(party.trip_id, lambda plan: {**plan, **PLAN})
    party.asha.put(f"{party.url}/reminders", json=to)
    assert send_reminders(site.trips, "https://site.example",
                          date(2027, 3, 9)) == {
                              "sent": 1, "gone": 0, "failed": 0}
    (url, *_), kwargs = posted[0]
    assert url == to["endpoint"]
    assert "vapid" in kwargs["headers"]["authorization"].lower()
    message = json.loads(http_ece.decrypt(
        kwargs["data"], private_key=private, auth_secret=auth))
    assert message["title"] == "Tomorrow: Bali"
    assert message["url"] == f"/trip/{party.trip_id}"


def test_the_morning_job_is_only_for_vercel(client, monkeypatch):
    monkeypatch.setenv("CRON_SECRET", "s3cret")
    assert client.get("/api/cron/reminders").status_code == 401
    assert client.get("/api/cron/reminders", headers={
        "authorization": "Bearer s3cret"}).json() == {
            "sent": 0, "gone": 0, "failed": 0}


@pytest.mark.parametrize("what", ["trip", "account"])
def test_everything_goes_with_the_trip_or_account(party, db, what):  # noqa: F811
    for browser in (party.asha, party.ravi):
        add(browser, party.url)
        browser.put(f"{party.url}/reminders", json=device(str(browser)[-9:-1]))
    party.asha.delete(party.url if what == "trip" else "/api/me")
    for table in ("trip_photos", "trip_reminders"):
        assert db.query(f"SELECT COUNT(*) FROM {table}") == [(0,)]


def test_deleting_an_account_takes_its_photos_out_of_groups(party, db):  # noqa: F811
    add(party.asha, party.url)
    add(party.ravi, party.url)
    party.ravi.put(f"{party.url}/reminders", json=device())
    party.ravi.delete("/api/me")
    assert len(party.asha.get(party.url).json()["photos"]) == 1
    for table in ("trip_reminders", "push_devices"):
        assert db.query(f"SELECT COUNT(*) FROM {table}") == [(0,)]
