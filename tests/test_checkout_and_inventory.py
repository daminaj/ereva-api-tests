"""Checkout rules: commercial integrity of free registrations and seat inventory."""
import pytest

from src import factories


def _checkout(client, event, quantity=1, **overrides):
    tier = event["ticketTiers"][0]
    body = {"eventId": event["id"], "ticketCategoryId": tier["id"], "quantity": quantity,
            **factories.buyer("QA Customer", overrides.pop("email", "qa.guest@ereva.test")), **overrides}
    return client.post("/orders/checkout", json=body)


@pytest.mark.smoke
@pytest.mark.contract
def test_signed_in_customer_gets_ticket_for_free_event(customer, customer_session, published_event, assert_schema):
    r = _checkout(customer, published_event, email=customer_session.email)
    assert r.status_code == 201, r.text
    assert_schema(r.json(), "checkout_free")
    ticket_code = r.json()["tickets"][0]["ticketCode"]

    wallet = customer.get("/tickets").json()
    assert ticket_code in {t["ticketCode"] for t in wallet}, "issued ticket must appear in the wallet"


@pytest.mark.regression
def test_inventory_decrements_after_checkout(anon, customer, customer_session, published_event):
    before = anon.get(f"/events/{published_event['id']}").json()["availableCapacity"]
    assert _checkout(customer, published_event, email=customer_session.email).status_code == 201
    after = anon.get(f"/events/{published_event['id']}").json()["availableCapacity"]
    assert after == before - 1


@pytest.mark.regression
def test_cannot_buy_more_seats_than_remain(customer, customer_session, published_event):
    r = _checkout(customer, published_event, quantity=3, email=customer_session.email)
    assert r.status_code == 409
    assert "left" in r.json()["message"].lower()


@pytest.mark.regression
def test_sold_out_event_rejects_further_orders(customer, customer_session, published_event):
    assert _checkout(customer, published_event, quantity=2, email=customer_session.email).status_code == 201
    r = _checkout(customer, published_event, quantity=1, email=customer_session.email)
    assert r.status_code == 409


@pytest.mark.regression
def test_guest_checkout_is_allowed(anon, published_event):
    r = _checkout(anon, published_event, email="qa.guest.portfolio@ereva.test")
    assert r.status_code == 201, r.text
    assert r.json()["guest"] is True


@pytest.mark.regression
@pytest.mark.parametrize("quantity", [0, -1, 51])
def test_quantity_boundaries_are_rejected(anon, published_event, quantity):
    assert _checkout(anon, published_event, quantity=quantity).status_code == 400


@pytest.mark.regression
@pytest.mark.parametrize("field,value", [
    ("email", "not-an-email"),
    ("name", "A"),
    ("phone", "123"),
])
def test_invalid_buyer_details_are_rejected(anon, published_event, field, value):
    assert _checkout(anon, published_event, **{field: value}).status_code == 400


@pytest.mark.regression
def test_checkout_on_cancelled_event_is_refused(anon, workspace, published_event):
    workspace.post(f"/workspace/events/{published_event['id']}/cancel")
    r = _checkout(anon, published_event)
    assert r.status_code in (404, 409), r.text
