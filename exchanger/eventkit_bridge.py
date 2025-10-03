import time
import urllib.parse

import objc
from typing import Optional
from Foundation import NSObject, NSRunLoop, NSDate, NSURL
from EventKit import (
    EKEventStore,
    EKEntityTypeEvent,
    EKAuthorizationStatusAuthorized,
    EKSpanThisEvent,
    EKSourceTypeExchange,
)


EXCHANGER_URL_SCHEME = "exchanger"
EXCHANGER_MARKER_PREFIX = "[EXCHANGER_ID]:"


def _nsdate_from_timestamp(ts: float):
    return NSDate.dateWithTimeIntervalSince1970_(ts)


def _timestamp_from_nsdate(nsdate):
    if nsdate is None:
        return None
    return nsdate.timeIntervalSince1970()


class EventKitBridge:
    def __init__(self, debug: bool = False):
        self.debug = debug
        self.store = EKEventStore.alloc().init()

    def log(self, *args):
        if self.debug:
            print("[EventKitBridge]", *args)

    def authorize(self) -> bool:
        status: int = EKEventStore.authorizationStatusForEntityType_(EKEntityTypeEvent)
        if status == EKAuthorizationStatusAuthorized:
            return True

        granted_flag = {"done": False, "granted": False}

        def completion(granted, error):
            granted_flag["granted"] = bool(granted)
            granted_flag["done"] = True

        self.store.requestAccessToEntityType_completion_(EKEntityTypeEvent, completion)

        # Spin the run loop until the user responds
        rl = NSRunLoop.currentRunLoop()
        start = time.time()
        while not granted_flag["done"]:
            rl.runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(0.05))
            if time.time() - start > 60 * 5:
                break
        return granted_flag["granted"]

    def list_calendars(self):
        return list(self.store.calendarsForEntityType_(EKEntityTypeEvent))

    def filter_calendars(self, *, source_types=None, calendar_titles=None):
        source_types = source_types or []
        src_types_norm = [s.lower().strip() for s in source_types]
        calendar_titles = set(t.strip().lower() for t in (calendar_titles or []) if t.strip())
        cals = []
        for cal in self.list_calendars():
            title = str(cal.title() or "")
            src = cal.source()
            src_title = str(src.title() or "")
            stype = src.sourceType()
            include = True
            if src_types_norm:
                # Map strings to EKSourceType constants
                mapped = []
                for s in src_types_norm:
                    s = s.lower().strip()
                    if s == "exchange":
                        mapped.append(EKSourceTypeExchange)
                include = stype in mapped or ("exchange" in src_types_norm and "exchange" in src_title.lower())
            if include and calendar_titles:
                include = title.lower() in calendar_titles
            if include:
                cals.append(cal)
        return cals

    def find_calendar_by_name(self, name: str):
        name_lower = (name or "").strip().lower()
        for cal in self.list_calendars():
            if (cal.title() or "").strip().lower() == name_lower:
                return cal
        return None

    def fetch_events(self, calendars, start_ts: float, end_ts: float):
        start = _nsdate_from_timestamp(start_ts)
        end = _nsdate_from_timestamp(end_ts)
        predicate = self.store.predicateForEventsWithStartDate_endDate_calendars_(start, end, calendars)
        events = list(self.store.eventsMatchingPredicate_(predicate))
        # Sort by start date for consistency
        events.sort(key=lambda e: _timestamp_from_nsdate(e.startDate()))
        return events

    def event_external_id(self, event) -> str:
        eid = event.calendarItemExternalIdentifier()
        if eid is None:
            # Fallback: use the volatile eventIdentifier
            eid = event.eventIdentifier()
        return str(eid or "")

    def make_marker_for_external_id(self, external_id: str) -> str:
        return f"{EXCHANGER_MARKER_PREFIX}{external_id}"

    def make_url_for_external_id(self, external_id: str):
        try:
            encoded = urllib.parse.quote(external_id, safe="")
            return NSURL.URLWithString_(f"{EXCHANGER_URL_SCHEME}://{encoded}")
        except Exception:
            return None

    def extract_external_id_from_event(self, event) -> Optional[str]:
        # Prefer URL
        try:
            url = event.URL()
            if url is not None:
                s = str(url.absoluteString() or "")
                if s.startswith(f"{EXCHANGER_URL_SCHEME}://"):
                    raw = s.split("://", 1)[1]
                    try:
                        return urllib.parse.unquote(raw)
                    except Exception:
                        pass
        except Exception:
            pass

        # Fallback to marker in notes
        notes = str(event.notes() or "")
        for line in notes.splitlines():
            if line.startswith(EXCHANGER_MARKER_PREFIX):
                return line[len(EXCHANGER_MARKER_PREFIX):].strip()
        return None

    def clone_fields(self, src_event, dest_event):
        # Core fields
        dest_event.setTitle_(src_event.title())
        dest_event.setLocation_(src_event.location())
        dest_event.setTimeZone_(src_event.timeZone())
        dest_event.setAllDay_(src_event.isAllDay())
        dest_event.setStartDate_(src_event.startDate())
        dest_event.setEndDate_(src_event.endDate())
        # Notes with marker handling is done in sink
        # Recurrence and alarms
        try:
            dest_event.setRecurrenceRules_(src_event.recurrenceRules())
        except Exception:
            pass
        try:
            dest_event.setAlarms_(src_event.alarms())
        except Exception:
            pass

    def save_event(self, event):
        ok, err = self.store.saveEvent_span_error_(event, EKSpanThisEvent, None)
        if not ok:
            raise RuntimeError(f"Failed to save event: {err}")

    def remove_event(self, event):
        ok, err = self.store.removeEvent_span_error_(event, EKSpanThisEvent, None)
        if not ok:
            raise RuntimeError(f"Failed to remove event: {err}")
