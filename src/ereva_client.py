"""Thin API client for the Ereva REST API (staging)."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass

import requests


def env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing environment variable {name}. See .env.example")
    return value


@dataclass
class Session:
    access_token: str
    email: str


def sign_in(email: str, password: str) -> Session:
    """Exchange email + password for a Supabase access token."""
    r = requests.post(
        f"{env('EREVA_SUPABASE_URL')}/auth/v1/token?grant_type=password",
        headers={"apikey": env("EREVA_SUPABASE_ANON_KEY")},
        json={"email": email, "password": password},
        timeout=30,
    )
    r.raise_for_status()
    return Session(access_token=r.json()["access_token"], email=email)


class ErevaClient:
    def __init__(self, base_url: str | None = None, session: Session | None = None,
                 organization_id: str | None = None):
        self.base_url = (base_url or env("EREVA_API_URL")).rstrip("/")
        self.http = requests.Session()
        if session:
            self.http.headers["Authorization"] = f"Bearer {session.access_token}"
        if organization_id:
            self.http.headers["x-organization-id"] = organization_id

    def request(self, method: str, path: str, **kwargs) -> requests.Response:
        kwargs.setdefault("timeout", 60)
        # Render free instances sleep: retry once on a cold-start gateway error.
        for attempt in range(2):
            response = self.http.request(method, f"{self.base_url}{path}", **kwargs)
            if response.status_code not in (502, 503, 504) or attempt == 1:
                return response
            time.sleep(10)
        return response

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, **kw):
        return self.request("POST", path, **kw)

    def patch(self, path, **kw):
        return self.request("PATCH", path, **kw)

    def delete(self, path, **kw):
        return self.request("DELETE", path, **kw)
