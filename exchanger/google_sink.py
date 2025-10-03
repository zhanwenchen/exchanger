"""
Google Calendar sink (stub)

To enable:
- Install: pip3 install google-api-python-client google-auth-httplib2 google-auth-oauthlib
- Create OAuth2 credentials and save token for offline access.
- Implement create/update/delete using Google Calendar API (events().insert/update/delete).

This file provides a shape-compatible interface with AppleCalendarSink for future extension.
"""

from typing import Dict, Tuple


class GoogleCalendarSink:
    def __init__(self, calendar_id: str):
        raise NotImplementedError(
            "GoogleCalendarSink is a stub. Provide credentials and implementation."
        )

    def _build_dest_index(self, start_ts: float, end_ts: float):
        raise NotImplementedError

    def upsert(self, src_event, dest_index: Dict[str, object]) -> Tuple[str, str]:
        raise NotImplementedError

    def delete(self, dest_event):
        raise NotImplementedError

