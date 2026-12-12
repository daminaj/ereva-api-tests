"""Organizer workspace: event lifecycle and publish rules."""
import datetime as dt

import pytest

from src import factories


@pytest.mark.smoke
def test_organizer_can_create_draft_event(draft_event):
    assert draft_event["status"] == "draft"
    assert draft_event["ticketsIssued"] == 0


@pytest.mark.regression
def test_publish_moves_event_to_public_catalog(anon, published_event):
    assert published_event["status"] == "published"
    assert anon.get(f"/events/{published_event['id']}").status_code == 200


@pytest.mark.regression
def test_cancel_hides_event_from_listing(anon, workspace, published_event):
    workspace.post(f"/workspace/events/{published_event['id']}/cancel")
    ids = {e["id"] for e in anon.get("/events").json()}
    assert published_event["id"] not in ids


@pytest.mark.regression
def test_draft_can_be_deleted(workspace):
    created = workspace.post("/workspace/events", json=factories.event_payload()).json()
    assert workspace.delete(f"/workspace/events/{created['id']}").status_code in (200, 204)


@pytest.mark.regression
def test_event_with_tickets_cannot_be_deleted(workspace, customer, customer_session, published_event):
    tier = published_event["ticketTiers"][0]
    customer.post("/orders/checkout", json={"eventId": published_event["id"], "ticketCategoryId": tier["id"],
                                            "quantity": 1, "name": "QA Customer",
                                            "email": customer_session.email, "phone": "+2348000000000"})
    r = workspace.delete(f"/workspace/events/{published_event['id']}")
    assert r.status_code == 409


@pytest.mark.regression
def test_event_must_end_after_it_starts(workspace):
    body = factories.event_payload()
    body["endTime"] = (dt.datetime.fromisoformat(body["startTime"]) - dt.timedelta(hours=1)).isoformat()
    r = workspace.post("/workspace/events", json=body)
    if r.status_code == 201:  # record the gap and clean up
        workspace.delete(f"/workspace/events/{r.json()['id']}")
    assert r.status_code == 400, "an event ending before it starts should be refused"


@pytest.mark.regression
@pytest.mark.parametrize("title", ["ab", "x" * 181])
def test_title_length_boundaries(workspace, title):
    body = factories.event_payload()
    body["title"] = title
    assert workspace.post("/workspace/events", json=body).status_code == 400


@pytest.mark.regression
@pytest.mark.parametrize("capacity", [0, 100001])
def test_capacity_boundaries(workspace, capacity):
    body = factories.event_payload(capacity=capacity)
    assert workspace.post("/workspace/events", json=body).status_code == 400


@pytest.mark.regression
def test_past_event_cannot_be_published(workspace):
    body = factories.event_payload(days_ahead=-10)
    created = workspace.post("/workspace/events", json=body)
    if created.status_code != 201:
        assert created.status_code == 400
        return
    event_id = created.json()["id"]
    try:
        assert workspace.post(f"/workspace/events/{event_id}/publish").status_code in (400, 409)
    finally:
        workspace.delete(f"/workspace/events/{event_id}")
