# Ereva API Tests — pytest + Postman/Newman

![API tests](https://github.com/daminaj/ereva-api-tests/actions/workflows/api-tests.yml/badge.svg)

Black-box regression suite for **Ereva**, a ticketing and digital-commerce platform (NestJS API, Supabase auth). It runs against the live staging API and checks the rules that cost money when they break: seat inventory, single-use tickets and role boundaries.

| | |
|---|---|
| **Stack** | Python 3.12, pytest, requests, jsonschema, Postman + Newman, Allure, pytest-html |
| **Coverage** | 52 pytest tests (smoke, regression, security, contract) + 24-request Postman collection (31 assertions) |
| **Found** | [DEF-003](https://github.com/daminaj/qa-leadership/blob/main/docs/06-bug-reports-and-triage.md#def-003--validation-runs-before-the-membership-check-api): body validation runs before the membership check |
| **CI** | GitHub Actions (PR smoke gate, full run on main, nightly) and a Jenkins declarative pipeline |

## What it tests
| Area | Examples |
|---|---|
| Catalog contract | Every public event matches a JSON Schema (currency enum, integer minor units, capacity never negative) |
| Checkout | Free tickets issue at once; seats decrement; oversell returns 409; quantity boundaries 0 / −1 / 51 rejected; guest checkout |
| Door admission | A ticket admits once; second scan is `already_used`; unknown and malformed codes rejected |
| Organizer workspace | Draft → publish → cancel lifecycle; drafts never public; events with tickets can't be deleted; title and capacity boundaries |
| Security | 401 on every customer route without a token; forged JWT rejected; customer gets 403 in someone else's workspace; organizer isn't platform admin |

## Design choices
- **Arrange through the API, assert through the API.** Each test creates its own event (prefix `QA Auto`) and cancels it in teardown, so tests are independent and can run in any order.
- **Contract tests** live in `schemas/` and fail with a readable list of broken fields.
- **Cold-start aware client**: Render's free tier sleeps, so the client retries once on 502/503/504 and CI wakes the API first.
- **Known defects stay visible**: DEF-003 is a `strict` xfail. When the fix ships, the test starts passing, the strict xfail fails the run, and someone promotes it to regression.

## Run it
```bash
pip install -r requirements.txt
cp .env.example .env       # add the staging test accounts
pytest -m smoke            # PR gate
pytest                     # everything, with HTML report: --html=reports/pytest.html
npx newman run postman/ereva-api.postman_collection.json -e postman/ereva-staging.postman_environment.json
python scripts/cleanup_test_data.py
```

## Structure
```
src/ereva_client.py        API client + Supabase sign-in
src/factories.py           test data builders
schemas/*.json             response contracts
tests/                     pytest suites by feature
postman/                   collection + environment template
.github/workflows/         GitHub Actions
Jenkinsfile                Jenkins pipeline with parallel stages
```

Part of [Damilola Najeem's QA portfolio](https://daminaj.github.io). Strategy, RTM and sign-off live in [qa-leadership](https://github.com/daminaj/qa-leadership).
