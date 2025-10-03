import datetime as _dt
from typing import List, Tuple

from EventKit import EKEvent

from .eventkit_bridge import EventKitBridge
from .apple_sink import AppleCalendarSink


def _now_ts() -> float:
    return _dt.datetime.now().timestamp()


def run_once(cfg: dict, *, debug: bool = False) -> Tuple[int, int, int]:
    bridge = EventKitBridge(debug=debug)
    if not bridge.authorize():
        raise RuntimeError("Calendar access not granted.")

    # Source calendars
    src_filters = cfg["source"].get("calendar_filters", {})
    src_calendars = bridge.filter_calendars(
        source_types=src_filters.get("source_types"),
        calendar_titles=src_filters.get("calendar_titles"),
    )
    if not src_calendars:
        raise RuntimeError("No source calendars found matching filters.")

    # Destination sink (Apple Calendar)
    if cfg["destination"].get("type", "apple") != "apple":
        raise RuntimeError("Only destination.type = 'apple' is implemented in this version.")
    dest = cfg["destination"]
    sink = AppleCalendarSink(
        bridge,
        dest["calendar_name"],
        preferred_source_types=dest.get("preferred_source_types"),
        preferred_source_titles=dest.get("preferred_source_titles"),
    )

    lookback_days = int(cfg["sync"].get("lookback_days", 30))
    lookahead_days = int(cfg["sync"].get("lookahead_days", 365))

    now = _now_ts()
    start_ts = now - lookback_days * 86400
    end_ts = now + lookahead_days * 86400

    # Build dest index for matching
    dest_index = sink._build_dest_index(start_ts, end_ts)

    # Fetch source events
    src_events = bridge.fetch_events(src_calendars, start_ts, end_ts)
    src_ids = set()
    created_or_updated = 0
    for e in src_events:
        sid, _ = sink.upsert(e, dest_index)
        src_ids.add(sid)
        created_or_updated += 1

    # Delete orphans
    deletes = 0
    if bool(cfg["sync"].get("delete_orphans", False)):
        for sid, de in list(dest_index.items()):
            if sid not in src_ids:
                sink.delete(de)
                deletes += 1

    return created_or_updated, deletes, len(src_events)
