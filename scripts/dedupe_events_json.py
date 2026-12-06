"""Regenerate a committed export JSON with persisted dedup and validation.

Usage:
    python scripts/dedupe_events_json.py [path] [--dry-run]

The site consumes web/src/data/events.json, normally written by "main.py export".
This script applies the same sanitise/dedup/validate rules to an existing file,
which makes the cleanup of a historical export deterministic and repeatable.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from db.schema import EventModel  # noqa: E402
from pipeline.export import (  # noqa: E402
    dedupe_events,
    event_to_dict,
    sanitize_event,
    sanitize_events,
    validate_events,
    write_export,
)

DEFAULT_PATH = ROOT / "web" / "src" / "data" / "events.json"


def _to_model(record: dict) -> EventModel:
    return EventModel(
        id=record["id"],
        source_type=record["sourceType"],
        source_name=record["sourceName"],
        title=record["title"],
        category=record["category"],
        city=record["city"],
        venue=record["venue"],
        start_date=record["startDate"],
        end_date=record["endDate"],
        price_range=record["priceRange"],
        ticket_url=record["ticketUrl"],
        image_url=record["imageUrl"],
        status=record["status"],
        confidence=record["confidence"],
        canonical_id=record["canonicalId"],
        scraped_at=record["scrapedAt"],
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", default=str(DEFAULT_PATH))
    parser.add_argument("--dry-run", action="store_true", help="report changes without writing")
    args = parser.parse_args(argv)

    path = Path(args.path)
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    original = json.loads(path.read_text(encoding="utf-8"))
    events = sanitize_events([_to_model(record) for record in original])
    merged = dedupe_events(events)
    issues = validate_events(merged)
    if issues:
        for issue in issues:
            print(f"error: {issue}", file=sys.stderr)
        print(f"Aborted: {len(issues)} invalid record(s); {path} unchanged", file=sys.stderr)
        return 1

    payload = [sanitize_event(event_to_dict(event)) for event in merged]
    removed = len(original) - len(merged)
    if args.dry_run:
        print(f"dry-run: {len(original)} -> {len(merged)}, would remove {removed}")
        return 0

    write_export(path, payload)
    print(f"wrote {path}: {len(original)} -> {len(merged)}, removed {removed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
