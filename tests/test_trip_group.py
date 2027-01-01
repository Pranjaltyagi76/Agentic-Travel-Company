"""Going together: invites, votes and shared costs, and who may see them."""

from types import SimpleNamespace

import pytest

from memory.group_store import MAX_MEMBERS
from tests.test_trip_edits import trip  # noqa: F401  (a saved trip)

NOBODY = "0" * 32


@pytest.fixture
def party(client, site, trip):  # noqa: F811
    """Asha's trip, which Ravi has joined."""
    run_id, trip_id = trip
    url = f"/api/trips/{trip_id}"
    group = client.post(f"{url}/invite", json={"name": "Asha"}).json()["group"]
    ravi = site.browser("ravi")
    joined = ravi.post(f"{url}/members", json={
        "code": group["invite"], "name": "  Ravi \n K "}).json()["group"]
    return SimpleNamespace(
        url=url, run_id=run_id, trip_id=trip_id, asha=client, ravi=ravi,
        code=group["invite"], asha_id=group["me"], ravi_id=joined["me"])


def group_of(browser, party):
    return browser.get(party.url).json()["group"]


def cost(party, **changes):
    return {"title": "Dinner", "amount": 900, "paid_by": party.asha_id,
            "split_between": [party.asha_id, party.ravi_id], **changes}


def test_joining_shows_only_chosen_names(party, site):
    for browser in (party.asha, party.ravi):
        assert group_of(browser, party)["members"] == [
            {"id": party.asha_id, "name": "Asha", "gone": False, "owner": True},
            {"id": party.ravi_id, "name": "Ravi K", "gone": False,
             "owner": False}]
    assert group_of(party.asha, party)["invite"] == party.code
    assert "invite" not in group_of(party.ravi, party)
    assert party.asha.get(f"/api/runs/{party.run_id}").json()[
        "group"] == group_of(party.asha, party)
    page = party.ravi.get(party.url)
    assert "@" not in page.text and page.json()["mine"] is False

    # It's on his list, marked as joined, and not twice on hers.
    assert [(t["trip_id"], t["joined"])
            for t in party.ravi.get("/api/trips").json()] == [
                (party.trip_id, True)]
    assert len(party.asha.get("/api/trips").json()) == 1

    # Opening the invite again changes nothing but the name.
    again = party.ravi.post(f"{party.url}/members", json={
        "code": party.code, "name": "Ravi"}).json()["group"]
    assert again["me"] == party.ravi_id and len(again["members"]) == 2


def test_the_plan_link_alone_opens_nothing_of_the_group(party, site):
    member = f"{party.url}/members/{party.ravi_id}"
    for browser, status in ((site.browser(), 401), (site.browser("eve"), 404)):
        assert group_of(browser, party) is None
        for method, url, body in (
            ("POST", f"{party.url}/members", {"code": "guess", "name": "E"}),
            ("POST", f"{party.url}/invite", {"name": "E"}),
            ("PUT", f"{party.url}/votes/hotel", {"option": 0}),
            ("POST", f"{party.url}/expenses", cost(party)),
            ("DELETE", f"{party.url}/expenses/{NOBODY}", None),
            ("DELETE", member, None),
        ):
            assert browser.request(method, url, json=body).status_code == status


def test_members_cant_change_the_trip_or_see_private_things(party):
    party.asha.put(f"{party.url}/packing",
                   json={"items": [{"name": "Secret snacks"}]})
    party.asha.put(f"{party.url}/bookings/hotel",
                   json={"name": "Secret Inn", "paid": 5})
    assert "Secret" not in party.ravi.get(party.url).text
    for path, body in (("choice", {"kind": "hotel", "option": 0}),
                       ("packing", {"items": []}),
                       ("days/1", {"lunch": "x"})):
        assert party.ravi.put(
            f"{party.url}/{path}", json=body).status_code == 404
    assert party.ravi.post(f"{party.url}/invite", json={}).status_code == 404
    assert party.ravi.delete(party.url).status_code == 404


def test_a_new_invite_link_ends_the_old_one(party, site):
    new = party.asha.post(f"{party.url}/invite", json={}).json()["group"]
    assert new["invite"] != party.code and len(new["members"]) == 2
    meera = site.browser("meera")
    for code, status in ((party.code, 404), (new["invite"], 200)):
        assert meera.post(f"{party.url}/members", json={
            "code": code, "name": "Meera"}).status_code == status


def test_names_are_needed(party, site, client):
    eve = site.browser("eve")
    for name in ("", "  ", "x" * 41):
        assert eve.post(f"{party.url}/members", json={
            "code": party.code, "name": name}).status_code == 422


def test_a_group_has_a_limit(party, site):
    for n in range(MAX_MEMBERS - 2):
        assert site.browser(f"p{n}").post(f"{party.url}/members", json={
            "code": party.code, "name": "P"}).status_code == 200
    assert site.browser("late").post(f"{party.url}/members", json={
        "code": party.code, "name": "L"}).status_code == 409
    # Someone already in can still open the invite.
    assert party.ravi.post(f"{party.url}/members", json={
        "code": party.code, "name": "R"}).status_code == 200


def test_one_vote_each_for_a_flight_and_a_hotel(party):
    def vote(browser, kind, option):
        return browser.put(f"{party.url}/votes/{kind}", json={"option": option})

    vote(party.asha, "hotel", 0)
    vote(party.ravi, "hotel", 0)
    votes = vote(party.ravi, "flight", 0).json()["group"]["votes"]
    assert len(votes) == 3
    assert {"member": party.ravi_id, "kind": "flight", "option": 0} in votes
    assert len(vote(party.ravi, "hotel", 0).json()["group"]["votes"]) == 3
    assert len(vote(party.ravi, "hotel", None).json()["group"]["votes"]) == 2
    for option in (99, -1, "x"):
        assert vote(party.ravi, "hotel", option).status_code == 422
    assert vote(party.ravi, "train", 0).status_code == 422
    assert "edited" not in party.asha.get(party.url).json()["plan"]


def test_costs_are_shared_and_deleted_by_whoever_added_them(party):
    url = f"{party.url}/expenses"
    added = party.asha.post(url, json=cost(party))
    assert added.status_code == 201
    party.ravi.post(url, json=cost(
        party, kind="payment", title="", paid_by=party.ravi_id,
        split_between=[party.asha_id], amount=450))
    dinner, payment = group_of(party.ravi, party)["expenses"]
    assert dinner == {**cost(party), "id": dinner["id"], "kind": "expense",
                      "added_by": party.asha_id}
    assert payment["kind"] == "payment" and payment["added_by"] == party.ravi_id

    assert party.ravi.delete(f"{url}/{dinner['id']}").status_code == 404
    assert len(party.ravi.delete(
        f"{url}/{payment['id']}").json()["group"]["expenses"]) == 1
    # The owner can delete anyone's.
    other = party.ravi.post(url, json=cost(party)).json()["group"]["expenses"][-1]
    assert len(party.asha.delete(
        f"{url}/{other['id']}").json()["group"]["expenses"]) == 1


def test_costs_that_make_no_sense_are_refused(party):
    for bad in ({"amount": 0}, {"amount": 1.5}, {"amount": 10**9}, {"title": " "},
                {"split_between": []}, {"paid_by": NOBODY},
                {"split_between": [NOBODY]}, {"kind": "payment"},
                {"kind": "payment", "split_between": [party.asha_id]}):
        assert party.asha.post(f"{party.url}/expenses",
                               json=cost(party, **bad)).status_code == 422
    assert group_of(party.asha, party)["expenses"] == []


def test_leaving_and_coming_back(party):
    mine = f"{party.url}/members/{party.ravi_id}"
    assert party.ravi.delete(
        f"{party.url}/members/{party.asha_id}").status_code == 403
    assert party.asha.delete(
        f"{party.url}/members/{party.asha_id}").status_code == 403

    # With shared costs his name stays, so what people owe still adds up.
    party.ravi.put(f"{party.url}/votes/hotel", json={"option": 0})
    party.asha.post(f"{party.url}/expenses", json=cost(party))
    assert party.ravi.delete(mine).json() == {"group": None}
    assert group_of(party.ravi, party) is None
    assert party.ravi.get("/api/trips").json() == []
    group = group_of(party.asha, party)
    assert group["members"][1]["gone"] is True and group["votes"] == []
    assert party.ravi.post(f"{party.url}/members", json={
        "code": party.code, "name": "Ravi"}).json()["group"]["me"] == party.ravi_id

    # Taken out by the owner, the old link doesn't let him back in.
    assert party.asha.delete(mine).status_code == 200
    assert party.ravi.post(f"{party.url}/members", json={
        "code": party.code, "name": "Ravi"}).status_code == 404


def test_deleting_an_account_removes_the_name_from_groups(party, db):
    party.asha.post(f"{party.url}/expenses", json=cost(party))
    party.ravi.delete("/api/me")
    assert group_of(party.asha, party)["members"][1] == {
        "id": party.ravi_id, "name": "Former member", "gone": True,
        "owner": False}
    assert db.query("SELECT COUNT(*) FROM trip_members "
                    "WHERE user_id IS NULL") == [(1,)]


@pytest.mark.parametrize("what", ["trip", "account"])
def test_deleting_a_trip_deletes_its_group(party, db, what):
    party.asha.post(f"{party.url}/expenses", json=cost(party))
    party.asha.put(f"{party.url}/votes/hotel", json={"option": 0})
    party.asha.delete(party.url if what == "trip" else "/api/me")
    for table in ("invites", "members", "votes", "expenses"):
        assert db.query(f"SELECT COUNT(*) FROM trip_{table}") == [(0,)]
    assert party.ravi.get("/api/trips").json() == []
