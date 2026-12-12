import json
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:  # local runs read .env; CI uses secrets
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from jsonschema import Draft202012Validator  # noqa: E402

from src.ereva_client import ErevaClient, env, sign_in  # noqa: E402
from src import factories  # noqa: E402


@pytest.fixture(scope="session")
def anon() -> ErevaClient:
    return ErevaClient()


@pytest.fixture(scope="session")
def customer_session():
    return sign_in(env("EREVA_CUSTOMER_EMAIL"), env("EREVA_CUSTOMER_PASSWORD"))


@pytest.fixture(scope="session")
def customer(customer_session) -> ErevaClient:
    return ErevaClient(session=customer_session)


@pytest.fixture(scope="session")
def organizer_session():
    return sign_in(env("EREVA_ORGANIZER_EMAIL"), env("EREVA_ORGANIZER_PASSWORD"))


@pytest.fixture(scope="session")
def organization_id(organizer_session) -> str:
    orgs = ErevaClient(session=organizer_session).get("/organizations/mine").json()
    assert orgs, "The organizer test account has no organization. Create one in the workspace first."
    return orgs[0]["id"]


@pytest.fixture(scope="session")
def workspace(organizer_session, organization_id) -> ErevaClient:
    return ErevaClient(session=organizer_session, organization_id=organization_id)


@pytest.fixture
def published_event(workspace):
    """A published free event with 2 seats. Cancelled again after the test."""
    created = workspace.post("/workspace/events", json=factories.event_payload(capacity=2))
    assert created.status_code == 201, created.text
    event = created.json()
    published = workspace.post(f"/workspace/events/{event['id']}/publish")
    assert published.status_code == 200, published.text
    yield published.json()
    workspace.post(f"/workspace/events/{event['id']}/cancel")


@pytest.fixture
def draft_event(workspace):
    created = workspace.post("/workspace/events", json=factories.event_payload())
    assert created.status_code == 201, created.text
    event = created.json()
    yield event
    workspace.delete(f"/workspace/events/{event['id']}")


def _load_schema(name):
    return json.loads((ROOT / "schemas" / f"{name}.json").read_text())


@pytest.fixture(scope="session")
def assert_schema():
    def _assert(instance, name):
        errors = sorted(Draft202012Validator(_load_schema(name)).iter_errors(instance), key=str)
        assert not errors, f"{name} contract broken: " + "; ".join(e.message for e in errors[:5])
    return _assert
