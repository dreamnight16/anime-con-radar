import argparse
import asyncio

from config import EXPORT_PATH
from logger import get_logger, setup_logging
from pipeline.export import (
    ExportValidationError,
    build_export,
    event_to_dict,
    sanitize_event,
    sanitize_str,
    write_export,
)

# 兼容旧调用方的私有别名；tests/test_main.py 与 tests/test_integration.py 直接引用这些名字。
_event_to_dict = event_to_dict
_sanitize_event = sanitize_event
_sanitize_str = sanitize_str

_log = get_logger(__name__)


async def cmd_scrape(args):
    from pipeline.orchestrator import Orchestrator
    orch = Orchestrator()
    if args.target == "all":
        await orch.scrape_all()
    elif args.target == "ticketing":
        await orch.scrape_ticketing()
    elif args.target == "social":
        await orch.scrape_social()


def cmd_export(args):
    from db.store import get_all_events, get_session
    session = get_session()
    try:
        events = get_all_events(session)
    finally:
        session.close()
    try:
        data = build_export(events)
    except ExportValidationError as exc:
        for issue in exc.issues:
            _log.error(f"Export validation: {issue}")
        _log.error(
            f"Export aborted: {len(exc.issues)} invalid record(s); {EXPORT_PATH} left unchanged"
        )
        raise SystemExit(1) from None
    write_export(EXPORT_PATH, data)
    _log.info(f"Exported {len(data)} events (filtered {len(events)-len(data)} expired)")


def cmd_notify(args):
    from pipeline.orchestrator import Orchestrator
    orch = Orchestrator()
    asyncio.run(orch.check_and_notify())


def cmd_run(args):
    asyncio.run(cmd_scrape(argparse.Namespace(target="all")))
    cmd_export(None)
    cmd_notify(None)


def cmd_stats(args):
    from db.store import get_all_events, get_session
    from pipeline.orchestrator import get_stats
    _log.info("=== Platform Health ===")
    for k, v in get_stats().items():
        _log.info(f"  {k}: {v}")
    session = get_session()
    try:
        events = get_all_events(session)
        by_source = {}
        for e in events:
            by_source[e.source_name] = by_source.get(e.source_name, 0) + 1
        _log.info(f"=== Events: {len(events)} total ===")
        for src, cnt in sorted(by_source.items()):
            _log.info(f"  {src}: {cnt}")
    finally:
        session.close()


def main():
    parser = argparse.ArgumentParser(prog="anime-scraper")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    sub = parser.add_subparsers(dest="command")

    scrape_p = sub.add_parser("scrape")
    scrape_p.add_argument("target", nargs="?", default="all", choices=["all", "ticketing", "social"])

    sub.add_parser("export")
    sub.add_parser("notify")
    sub.add_parser("run")
    sub.add_parser("stats")

    args = parser.parse_args()
    setup_logging(level=args.log_level)

    from config import validate_config
    for warning in validate_config():
        _log.warning(warning)

    if args.command == "scrape":
        asyncio.run(cmd_scrape(args))
    elif args.command == "export":
        cmd_export(args)
    elif args.command == "notify":
        cmd_notify(args)
    elif args.command == "run":
        cmd_run(args)
    elif args.command == "stats":
        cmd_stats(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
