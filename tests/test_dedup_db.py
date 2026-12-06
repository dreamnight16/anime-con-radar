from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from db.schema import Base, EventModel
from db.store import get_all_events, upsert_event
from pipeline.dedup import make_fingerprint
from pipeline.orchestrator import compact_duplicates


def make_session(tmp_path) -> Session:
    engine = create_engine(f"sqlite:///{tmp_path / 'events.db'}")
    Base.metadata.create_all(engine)
    return Session(engine)


def make_event(event_id: str, confidence: float, venue: str = "") -> EventModel:
    item = EventModel(
        id=event_id,
        source_type="social",
        source_name="weibo",
        title="同源重复活动",
        category="漫展",
        city="上海",
        venue=venue,
        start_date="2026-12-20",
        confidence=confidence,
    )
    item.fingerprint = make_fingerprint(item)
    return item


def test_compact_duplicates_deletes_merged_rows(tmp_path):
    session = make_session(tmp_path)
    survivor = make_event("a", 0.9)
    merged_away = make_event("b", 0.5, "上海展览中心")
    assert upsert_event(session, survivor) is True
    assert upsert_event(session, merged_away) is True
    session.commit()
    assert len(get_all_events(session)) == 2

    before, removed = compact_duplicates(session)

    rows = get_all_events(session)
    assert (before, removed) == (2, 1)
    assert [row.id for row in rows] == ["a"]
    assert rows[0].venue == "上海展览中心"
    assert rows[0].source_name == "weibo"


def test_force_upsert_bypasses_scraped_at_freshness(tmp_path):
    session = make_session(tmp_path)
    original = make_event("a", 0.9)
    original.scraped_at = "2020-01-01T00:00:00"
    assert upsert_event(session, original) is True
    session.commit()

    stale_update = make_event("a", 0.9)
    stale_update.scraped_at = "2020-01-01T00:00:00"
    stale_update.title = "更新后的标题"
    assert upsert_event(session, stale_update) is False
    session.commit()
    assert get_all_events(session)[0].title == "同源重复活动"

    assert upsert_event(session, stale_update, force=True) is False
    session.commit()
    assert get_all_events(session)[0].title == "更新后的标题"


def test_delete_events_ignores_empty_list(tmp_path):
    from db.store import delete_events

    session = make_session(tmp_path)
    assert delete_events(session, []) == 0
