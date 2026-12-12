"""Public catalog: what any visitor (or search engine) can read without signing in."""
import pytest


@pytest.mark.smoke
@pytest.mark.contract
def test_health_reports_ok(anon, assert_schema):
    r = anon.get("/health")
    assert r.status_code == 200
    assert_schema(r.json(), "health")


@pytest.mark.smoke
@pytest.mark.contract
def test_public_events_match_contract(anon, assert_schema):
    r = anon.get("/events")
    assert r.status_code == 200
    events = r.json()
    assert isinstance(events, list) and events, "staging should always list at least one event"
    for event in events:
        assert_schema(event, "event_summary")


@pytest.mark.regression
def test_public_events_never_oversold(anon):
    for event in anon.get("/events").json():
        assert 0 <= event["availableCapacity"] <= event["totalCapacity"], event["id"]


@pytest.mark.regression
def test_public_list_hides_drafts(anon, draft_event):
    ids = {e["id"] for e in anon.get("/events").json()}
    assert draft_event["id"] not in ids


@pytest.mark.regression
def test_draft_event_detail_is_not_public(anon, draft_event):
    assert anon.get(f"/events/{draft_event['id']}").status_code == 404


@pytest.mark.regression
@pytest.mark.parametrize("when", ["week", "month"])
def test_events_filter_by_period_returns_list(anon, when):
    r = anon.get("/events", params={"when": when})
    assert r.status_code == 200
    assert isinstance(r.json(), list)


@pytest.mark.regression
def test_search_with_no_match_returns_empty_list(anon):
    r = anon.get("/events", params={"q": "zz-no-such-event-qa-0000"})
    assert r.status_code == 200
    assert r.json() == []


@pytest.mark.regression
def test_unknown_event_returns_404(anon):
    assert anon.get("/events/00000000-0000-4000-8000-000000000000").status_code == 404


@pytest.mark.regression
def test_payment_providers_are_in_test_mode_on_staging(anon):
    providers = anon.get("/payments/providers").json()
    assert providers, "at least one provider expected"
    assert all(p.get("testMode") for p in providers), "staging must never use live payment keys"
