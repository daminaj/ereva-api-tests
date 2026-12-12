"""Cancel or delete every event this suite created ("QA Auto" prefix). Safe to run any time."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from src.ereva_client import ErevaClient, env, sign_in  # noqa: E402

session = sign_in(env("EREVA_ORGANIZER_EMAIL"), env("EREVA_ORGANIZER_PASSWORD"))
org = ErevaClient(session=session).get("/organizations/mine").json()[0]["id"]
ws = ErevaClient(session=session, organization_id=org)
removed = 0
for event in ws.get("/workspace/events").json():
    if not event["title"].startswith("QA Auto"):
        continue
    if event["status"] == "draft" and ws.delete(f"/workspace/events/{event['id']}").status_code in (200, 204):
        removed += 1
    elif event["status"] == "published":
        ws.post(f"/workspace/events/{event['id']}/cancel")
        removed += 1
print(f"Cleaned up {removed} test events")
