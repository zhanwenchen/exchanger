from typing import Dict, List, Optional, Tuple

from Foundation import NSURL
from EventKit import (
    EKEvent,
    EKCalendar,
    EKEntityTypeEvent,
    EKSourceTypeLocal,
    EKSourceTypeCalDAV,
    EKSourceTypeExchange,
)

try:
    # Not always present on older SDKs, guard import
    from EventKit import EKSourceTypeSubscribed  # type: ignore
except Exception:  # pragma: no cover
    EKSourceTypeSubscribed = None  # type: ignore

from .eventkit_bridge import EventKitBridge, EXCHANGER_MARKER_PREFIX


class AppleCalendarSink:
    def __init__(self, bridge: EventKitBridge, calendar_name: str, *, preferred_source_types: Optional[List[str]] = None, preferred_source_titles: Optional[List[str]] = None):
        self.bridge = bridge
        self.calendar_name = calendar_name
        self.preferred_source_types = [s.lower() for s in (preferred_source_types or ["local", "caldav"])]
        self.preferred_source_titles = [s.strip().lower() for s in (preferred_source_titles or []) if s.strip()]

        cal = self._find_writable_calendar_by_name(calendar_name)
        if cal is None:
            cal = self._create_calendar(calendar_name)
        if cal is None:
            raise RuntimeError(
                f"Destination calendar '{calendar_name}' not found and could not be created. Create it in Calendar.app and retry."
            )
        self.calendar = cal

    def _find_writable_calendar_by_name(self, name: str):
        name_lower = (name or "").strip().lower()
        writable = []
        any_match = []
        for cal in self.bridge.list_calendars():
            if (cal.title() or "").strip().lower() == name_lower:
                any_match.append(cal)
                try:
                    if bool(cal.allowsContentModifications()):
                        writable.append(cal)
                except Exception:
                    pass
        # Prefer writable
        if writable:
            return writable[0]
        # If only read-only matches exist, return None to force creation elsewhere
        return None

    def _create_calendar(self, name: str):
        store = self.bridge.store
        # Build allowed type mapping and filter
        type_order = []
        for t in self.preferred_source_types:
            if t in ("local",):
                type_order.append(EKSourceTypeLocal)
            elif t in ("caldav", "icloud"):
                type_order.append(EKSourceTypeCalDAV)
            elif t in ("exchange",):
                # Generally avoid Exchange for destination, but allow if explicitly requested
                type_order.append(EKSourceTypeExchange)
            elif t in ("subscribed",) and EKSourceTypeSubscribed is not None:
                type_order.append(EKSourceTypeSubscribed)

        def type_rank(src):
            t = src.sourceType()
            return type_order.index(t) if t in type_order else None

        # Collect sources with ranks
        ranked = []
        for src in list(store.sources()):
            r = type_rank(src)
            if r is None:
                continue  # exclude unsupported types
            title = (src.title() or "").strip().lower()
            title_boost = -1 if title in self.preferred_source_titles else 0
            ranked.append((r, title_boost, title, src))

        # Add default source at very front if it’s allowed
        try:
            default_cal = store.defaultCalendarForNewEvents()
            if default_cal is not None and default_cal.source() is not None:
                src = default_cal.source()
                r = type_rank(src)
                if r is not None:
                    title = (src.title() or "").strip().lower()
                    ranked.append((-1, -1 if title in self.preferred_source_titles else 0, title, src))
        except Exception:
            pass

        if not ranked:
            return None

        # Sort by rank, then title boost, then title to stabilize
        ranked.sort(key=lambda x: (x[0], x[1], x[2]))

        # Try to create on the first viable source
        for _, _, _, src in ranked:
            try:
                # Skip obviously read-only sources like Subscribed, unless explicitly requested
                if EKSourceTypeSubscribed is not None and src.sourceType() == EKSourceTypeSubscribed and "subscribed" not in self.preferred_source_types:
                    continue
                cal = EKCalendar.calendarForEntityType_eventStore_(EKEntityTypeEvent, store)
                cal.setTitle_(name)
                cal.setSource_(src)
                ok, err = store.saveCalendar_commit_error_(cal, True, None)
                if ok and bool(cal.allowsContentModifications()):
                    return cal
            except Exception:
                continue
        return None

    def _build_dest_index(self, start_ts: float, end_ts: float) -> Dict[str, EKEvent]:
        events = self.bridge.fetch_events([self.calendar], start_ts, end_ts)
        idx: Dict[str, EKEvent] = {}
        for e in events:
            src_id = self.bridge.extract_external_id_from_event(e)
            if src_id:
                idx[src_id] = e
        return idx

    def _ensure_marker(self, event: EKEvent, external_id: str):
        marker = self.bridge.make_marker_for_external_id(external_id)
        url = self.bridge.make_url_for_external_id(external_id)
        if url is not None:
            event.setURL_(url)
        notes = (event.notes() or "")
        lines = [l for l in notes.splitlines() if not l.startswith(EXCHANGER_MARKER_PREFIX)]
        lines.insert(0, marker)
        event.setNotes_("\n".join(lines))

    def upsert(self, src_event: EKEvent, dest_index: Dict[str, EKEvent]) -> Tuple[str, str]:
        src_id = self.bridge.event_external_id(src_event)
        dest_event = dest_index.get(src_id)
        if dest_event is None:
            # Create new
            dest_event = EKEvent.eventWithEventStore_(self.bridge.store)
            dest_event.setCalendar_(self.calendar)

        self.bridge.clone_fields(src_event, dest_event)
        self._ensure_marker(dest_event, src_id)
        self.bridge.save_event(dest_event)
        return src_id, dest_event.eventIdentifier()

    def delete(self, dest_event: EKEvent):
        self.bridge.remove_event(dest_event)
