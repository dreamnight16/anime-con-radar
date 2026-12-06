import json
from datetime import date
from pathlib import Path

import pytest

from db.schema import EventModel
from pipeline.dedup import make_fingerprint
from pipeline.export import (
    ExportValidationError,
    build_export,
    dedupe_events,
    validate_events,
    write_export,
)

ROOT = Path(__file__).resolve().parents[1]
EVENTS_JSON = ROOT / "web" / "src" / "data" / "events.json"


def event(**overrides) -> EventModel:
    values = {
        "id": "ev-1",
        "source_type": "social",
        "source_name": "weibo",
        "title": "测试漫展",
        "category": "漫展",
        "city": "上海",
        "venue": "",
        "start_date": "2026-12-20",
        "confidence": 0.9,
    }
    values.update(overrides)
    return EventModel(**values)


def test_dedupe_merges_same_fingerprint_and_merges_fields():
    high = event(id="a", confidence=0.9)
    low = event(id="b", confidence=0.5, venue="上海新国际博览中心")
    merged = dedupe_events([low, high])
    assert len(merged) == 1
    assert merged[0].id == "a"
    assert merged[0].venue == "上海新国际博览中心"


def test_dedupe_keeps_same_title_different_dates():
    first = event(id="a", start_date="2026-12-20")
    later = event(id="b", start_date="2027-01-20")
    assert len(dedupe_events([first, later])) == 2


def test_dedupe_keeps_same_title_different_cities():
    shanghai = event(id="a", city="上海")
    beijing = event(id="b", city="北京")
    assert len(dedupe_events([shanghai, beijing])) == 2


def test_dedupe_survivor_is_deterministic_for_equal_confidence():
    first = event(id="b", confidence=0.9)
    second = event(id="a", confidence=0.9, venue="国家会展中心")
    assert [item.id for item in dedupe_events([first, second])] == ["a"]
    assert [item.id for item in dedupe_events([second, first])] == ["a"]


@pytest.mark.parametrize(
    ("bad", "needle"),
    [
        (event(id=""), "id"),
        (event(source_type="forum"), "source_type"),
        (event(title="   "), "title"),
        (event(category=""), "category"),
        (event(start_date=""), "start_date"),
        (event(start_date="2026-13-01"), "start_date"),
        (event(end_date="2026-12-01"), "end_date"),
        (event(venue="上海展览中心", city=""), "city"),
        (
            event(
                source_type="ticketing",
                source_name="bilibili",
                ticket_url="https://example.com/ticket",
            ),
            "ticket_url",
        ),
        (event(scraped_at="not-a-date"), "scraped_at"),
    ],
)
def test_validation_rejects_invalid_records(bad, needle):
    issues = validate_events([bad])
    assert issues
    assert any(needle in issue for issue in issues)
    with pytest.raises(ExportValidationError):
        build_export([bad], today=date(2026, 12, 6))


def test_build_export_drops_expired_but_still_validates_them():
    expired = event(id="old", start_date="2026-01-01", end_date="2026-01-02")
    assert build_export([expired], today=date(2026, 12, 6)) == []

    broken = event(id="broken", start_date="2026-01-01", end_date="2026-12-31")
    broken.venue = "上海展览中心"
    broken.city = ""
    with pytest.raises(ExportValidationError):
        build_export([broken], today=date(2026, 12, 6))


def test_write_export_is_atomic_on_failure(tmp_path):
    target = tmp_path / "events.json"
    target.write_text("old", encoding="utf-8")
    with pytest.raises(TypeError):
        write_export(target, [{"not": "json", "value": {1, 2}}])
    assert target.read_text(encoding="utf-8") == "old"


def _load_committed() -> list[EventModel]:
    rows = json.loads(EVENTS_JSON.read_text(encoding="utf-8"))
    return [
        EventModel(
            id=row["id"],
            source_type=row["sourceType"],
            source_name=row["sourceName"],
            title=row["title"],
            category=row["category"],
            city=row["city"],
            venue=row["venue"],
            start_date=row["startDate"],
            end_date=row["endDate"],
            price_range=row["priceRange"],
            ticket_url=row["ticketUrl"],
            image_url=row["imageUrl"],
            status=row["status"],
            confidence=row["confidence"],
            canonical_id=row["canonicalId"],
            scraped_at=row["scrapedAt"],
        )
        for row in rows
    ]


def test_committed_export_has_no_duplicate_fingerprints():
    events = _load_committed()
    fingerprints = [make_fingerprint(item) for item in events]
    assert len(fingerprints) == len(set(fingerprints))
    assert len(dedupe_events(events)) == len(events)


def test_committed_export_passes_validation_and_build_export():
    events = _load_committed()
    assert validate_events(events) == []
    payload = build_export(events, today=date(2026, 12, 6))
    assert len(payload) == len(events)
    for row in payload:
        assert set(row) == {
            "id", "sourceType", "sourceName", "title", "category", "city",
            "venue", "startDate", "endDate", "priceRange", "ticketUrl",
            "imageUrl", "status", "confidence", "canonicalId", "scrapedAt",
        }
