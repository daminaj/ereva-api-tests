"""Door check-in: a ticket admits exactly once."""
import pytest


@pytest.fixture
def issued_ticket(customer, customer_session, published_event):
    tier = published_event["ticketTiers"][0]
    r = customer.post("/orders/checkout", json={
        "eventId": published_event["id"], "ticketCategoryId": tier["id"], "quantity": 1,
        "name": "QA Customer", "email": customer_session.email, "phone": "+2348000000000"})
    assert r.status_code == 201, r.text
    return r.json()["tickets"][0]


@pytest.mark.smoke
@pytest.mark.contract
def test_valid_ticket_is_admitted(workspace, issued_ticket, assert_schema):
    r = workspace.post("/workspace/admissions/validate", json={"codeOrPayload": issued_ticket["qrPayload"]})
    assert r.status_code == 200
    assert_schema(r.json(), "admission")
    assert r.json()["result"] == "admitted"


@pytest.mark.regression
def test_ticket_cannot_be_used_twice(workspace, issued_ticket):
    first = workspace.post("/workspace/admissions/validate", json={"codeOrPayload": issued_ticket["qrPayload"]})
    second = workspace.post("/workspace/admissions/validate", json={"codeOrPayload": issued_ticket["qrPayload"]})
    assert first.json()["result"] == "admitted"
    assert second.json()["valid"] is False
    assert second.json()["result"] == "already_used"


@pytest.mark.regression
def test_ticket_code_works_as_well_as_qr_payload(workspace, issued_ticket):
    r = workspace.post("/workspace/admissions/validate", json={"codeOrPayload": issued_ticket["ticketCode"]})
    assert r.json()["result"] == "admitted"


@pytest.mark.regression
def test_unknown_code_is_invalid(workspace):
    r = workspace.post("/workspace/admissions/validate", json={"codeOrPayload": "ereva:t:NOTAREALTICKET00"})
    assert r.status_code == 200
    assert r.json()["result"] == "invalid"


@pytest.mark.regression
@pytest.mark.parametrize("payload", ["", "abc", "x" * 201])
def test_malformed_codes_are_rejected(workspace, payload):
    assert workspace.post("/workspace/admissions/validate", json={"codeOrPayload": payload}).status_code == 400
