"""Export pipeline: sanitise, deduplicate, validate and write the public JSON.

The scrapers keep raw rows in SQLite; this module is the single gate between the
database and the file the site consumes.  Validation failures raise instead of
silently dropping rows, so a broken scraper cannot quietly shrink the feed.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

from db.schema import EventModel
from pipeline.dedup import deduplicate

REQUIRED_FIELDS = (
    "id",
    "source_type",
    "source_name",
    "title",
    "category",
    "start_date",
)
SOURCE_TYPES = frozenset({"ticketing", "social"})

# Ticket URLs must belong to the platform that reported the event.  Unknown
# platforms are left unchecked; the point is to catch cross-platform copy/paste,
# not to maintain an exhaustive allowlist.
TICKET_HOSTS: dict[str, frozenset[str]] = {
    "bilibili": frozenset({"show.bilibili.com", "bilibili.com"}),
    "damai": frozenset({"damai.cn", "m.damai.cn"}),
    "maoyan": frozenset({"maoyan.com", "m.maoyan.com"}),
    "showstart": frozenset({"showstart.com", "m.showstart.com"}),
    "piaoxingqiu": frozenset({"piaoxingqiu.com", "m.piaoxingqiu.com"}),
    "yongle": frozenset({"228.com.cn", "yongle.com"}),
    "nyato": frozenset({"nyato.com"}),
    "chinajoy": frozenset({"chinajoy.net"}),
    "ciefc": frozenset({"ciefc.com"}),
}

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SCRIPT_RE = re.compile(r"<script[^>]*>.*?</script>", re.DOTALL | re.IGNORECASE)
_HTML_RE = re.compile(r"<[^>]+>")


class ExportValidationError(ValueError):
    """Raised when exported records would violate the public data contract."""

    def __init__(self, issues: list[str]):
        self.issues = issues
        head = "; ".join(issues[:5])
        if len(issues) > 5:
            head += f"; (+{len(issues) - 5} more)"
        super().__init__(f"{len(issues)} invalid record(s): {head}")


def sanitize_str(value: str) -> str:
    value = _SCRIPT_RE.sub("", value)
    return _HTML_RE.sub("", value)


def sanitize_event(record: dict) -> dict:
    for key in ("title", "venue", "category", "city"):
        if key in record and isinstance(record[key], str):
            record[key] = sanitize_str(record[key])
    return record


def event_to_dict(event: EventModel) -> dict:
    return {
        "id": event.id,
        "sourceType": event.source_type,
        "sourceName": event.source_name,
        "title": event.title,
        "category": event.category,
        "city": event.city,
        "venue": event.venue,
        "startDate": event.start_date,
        "endDate": event.end_date,
        "priceRange": event.price_range,
        "ticketUrl": event.ticket_url,
        "imageUrl": event.image_url,
        "status": event.status,
        "confidence": event.confidence,
        "canonicalId": event.canonical_id,
        "scrapedAt": event.scraped_at,
    }


def sanitize_events(events: list[EventModel]) -> list[EventModel]:
    for event in events:
        event.title = sanitize_str(event.title)
        event.category = sanitize_str(event.category)
        event.city = sanitize_str(event.city)
        event.venue = sanitize_str(event.venue)
    return events


def dedupe_events(events: list[EventModel]) -> list[EventModel]:
    """Merge duplicates deterministically.

    deduplicate keeps the first record of a fingerprint group and the input
    order decides the winner when confidence ties.  Sorting by (date, id) makes
    the surviving row independent of SQLite order and scraper timing.
    """
    ordered = sorted(events, key=lambda event: (event.start_date or "", event.id))
    return deduplicate(ordered)


def validate_events(events: list[EventModel]) -> list[str]:
    issues: list[str] = []
    for event in events:
        event_id = event.id or "<missing id>"
        for field in REQUIRED_FIELDS:
            value = getattr(event, field)
            if not isinstance(value, str) or not value.strip():
                issues.append(f"{event_id}: missing required field {field}")

        if event.source_type and event.source_type not in SOURCE_TYPES:
            issues.append(f"{event_id}: unsupported source_type {event.source_type!r}")

        start = _parse_date(event.start_date, event_id, "start_date", issues)
        end = _parse_date(event.end_date, event_id, "end_date", issues)
        if start and end and end < start:
            issues.append(
                f"{event_id}: end_date {event.end_date} is before start_date {event.start_date}"
            )

        if event.venue.strip() and not event.city.strip():
            issues.append(f"{event_id}: venue {event.venue!r} has no city")

        if event.ticket_url:
            parsed = urlparse(event.ticket_url)
            host = (parsed.hostname or "").lower()
            if parsed.scheme not in ("http", "https"):
                issues.append(f"{event_id}: ticket_url is not http(s): {event.ticket_url!r}")
            elif event.source_type == "ticketing":
                allowed = TICKET_HOSTS.get(event.source_name)
                if allowed and host not in allowed:
                    issues.append(
                        f"{event_id}: ticket_url host {host!r} does not belong to "
                        f"{event.source_name}"
                    )

        if event.scraped_at:
            try:
                datetime.fromisoformat(event.scraped_at)
            except (TypeError, ValueError):
                issues.append(f"{event_id}: scraped_at is not ISO 8601: {event.scraped_at!r}")

        if not 0.0 <= event.confidence <= 1.0:
            issues.append(f"{event_id}: confidence {event.confidence} outside [0, 1]")
    return issues


def _parse_date(value: str | None, event_id: str, field: str, issues: list[str]) -> date | None:
    if not value:
        return None
    if not _DATE_RE.match(value):
        issues.append(f"{event_id}: {field} is not YYYY-MM-DD: {value!r}")
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        issues.append(f"{event_id}: {field} is not a real date: {value!r}")
        return None


def _is_active(event: EventModel, today: date) -> bool:
    if event.status == "已结束":
        return False
    start = date.fromisoformat(event.start_date)
    cutoff = date.fromisoformat(event.end_date) if event.end_date else start + timedelta(days=7)
    return cutoff >= today


def build_export(events: list[EventModel], today: date | None = None) -> list[dict]:
    """Return the validated payload for the public JSON.

    Expired events are dropped after validation; malformed rows are never
    silently skipped.
    """
    today = today or date.today()
    prepared = dedupe_events(sanitize_events(list(events)))
    issues = validate_events(prepared)
    if issues:
        raise ExportValidationError(issues)
    return [sanitize_event(event_to_dict(event)) for event in prepared if _is_active(event, today)]


def write_export(path: str | Path, payload: list[dict]) -> None:
    """Write atomically so a failure cannot truncate the published file."""
    target = Path(path)
    tmp = target.with_name(target.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    os.replace(tmp, target)
