"""Authentication and role boundaries (OWASP API1/API2/API5)."""
import pytest

PROTECTED = ["/me", "/tickets", "/orders", "/installments", "/access/library"]


@pytest.mark.security
@pytest.mark.smoke
@pytest.mark.parametrize("path", PROTECTED)
def test_customer_routes_require_sign_in(anon, path):
    assert anon.get(path).status_code == 401


@pytest.mark.security
def test_forged_token_is_rejected(path="/me"):
    from src.ereva_client import ErevaClient, Session
    forged = ErevaClient(session=Session(access_token="eyJhbGciOiJIUzI1NiJ9.e30.forged", email="x"))
    assert forged.get(path).status_code == 401


@pytest.mark.security
def test_customer_cannot_read_another_organizations_workspace(customer, organization_id):
    customer.http.headers["x-organization-id"] = organization_id
    try:
        r = customer.get("/workspace/events")
        assert r.status_code == 403
    finally:
        customer.http.headers.pop("x-organization-id", None)


@pytest.mark.security
def test_customer_cannot_create_events(customer, organization_id):
    from src import factories
    r = customer.post("/workspace/events", json=factories.event_payload(),
                      headers={"x-organization-id": organization_id})
    assert r.status_code == 403


@pytest.mark.security
@pytest.mark.xfail(reason="DEF-003: body validation runs before the membership check, so a non-member "
                          "learns the request schema (400 instead of 403). Low severity.", strict=True)
def test_non_member_gets_403_before_validation(customer, organization_id):
    r = customer.post("/workspace/events", json={}, headers={"x-organization-id": organization_id})
    assert r.status_code == 403


@pytest.mark.security
def test_workspace_route_without_organization_header_is_refused(organizer_session):
    from src.ereva_client import ErevaClient
    r = ErevaClient(session=organizer_session).get("/workspace/events")
    assert r.status_code in (400, 403)


@pytest.mark.security
def test_organizer_is_not_platform_admin(workspace):
    assert workspace.get("/admin/overview").status_code == 403


@pytest.mark.security
def test_profile_does_not_leak_other_users(customer, customer_session):
    me = customer.get("/me").json()
    assert me["email"] == customer_session.email
    assert me["isPlatformAdmin"] is False
