"""Test data builders. Every object gets a unique, recognisable name."""
from __future__ import annotations

import datetime as dt
import uuid

PREFIX = "QA Auto"


def unique(label: str) -> str:
    return f"{PREFIX} {label} {uuid.uuid4().hex[:6]}"


def event_payload(capacity: int = 2, price: int = 0, currency: str = "NGN", days_ahead: int = 30) -> dict:
    start = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=days_ahead)
    return {
        "title": unique("Event"),
        "description": "Created by the automated API suite. Safe to ignore.",
        "category": "Workshops",
        "startTime": start.isoformat(),
        "endTime": (start + dt.timedelta(hours=3)).isoformat(),
        "venueName": "QA Hall",
        "venueAddress": "1 Test Street",
        "city": "Lagos",
        "ticketTiers": [
            {"name": "General", "priceAmount": price, "currency": currency, "totalCapacity": capacity}
        ],
    }


def buyer(name: str, email: str, phone: str = "+2348000000000") -> dict:
    return {"name": name, "email": email, "phone": phone}
