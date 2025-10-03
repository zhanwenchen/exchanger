# Exchanger Daemon

- Mirrors OS-level Exchange calendar events (via macOS EventKit) into a target sub-calendar.
- Supports Apple Calendar as a destination today; Google Calendar sink is stubbed for future use.

**Requirements**

- macOS (EventKit)
- Python 3.9+
- PyObjC for EventKit access: `pip3 install pyobjc`
- Or conda `conda create -n exchanger python pyobjc-core eventkit`

**Overview**

- Source: Exchange calendars configured in macOS (System Settings → Internet Accounts → Exchange) and visible in Apple Calendar.
- Destination: An Apple Calendar calendar (recommend an empty, dedicated calendar, e.g. "Exchanger Mirror").
- Sync model: Periodic poll. Copies/updates events by mirroring fields. Recurrence, alarms, and all‑day flags are carried over when possible.
- Identity: Each mirrored event is tagged via the `URL` property and a marker in `notes` so updates can be matched later without a database.

**Install**

- Install dependencies:
  - `python3 -m pip install --upgrade pyobjc`
- Create a destination calendar in Apple Calendar (e.g. "Exchanger Mirror"). Ensure it is writable (e.g. iCloud or On My Mac/local). Note: Some sources don’t allow programmatic calendar creation.
- Copy `config.example.json` to `config.json` and edit as needed.

**Run once (foreground)**

- `python3 -m exchanger.main --config config.json --once`

The first run will prompt for Calendar access permissions. Approve when macOS prompts.

**Run as a LaunchAgent (daemonized polling)**

- Copy `launchd/com.exchanger.mirror.plist` to `~/Library/LaunchAgents/com.exchanger.mirror.plist`
- Edit the `ProgramArguments` path to your Python and repo location (use `-m exchanger.main`).
- Load: `launchctl load ~/Library/LaunchAgents/com.exchanger.mirror.plist`
- Check: `launchctl list | grep exchanger`

The sample plist uses `StartInterval` to run every 5 minutes.

**Config** (`config.json`)

- `source.calendar_filters.source_types`: `["Exchange"]` to pull only Exchange calendars.
- `source.calendar_filters.calendar_titles`: optional explicit calendar name allowlist.
- `destination.calendar_name`: the exact Apple Calendar calendar to mirror into.
- `destination.preferred_source_types`: order of sources to create the calendar in when missing (default `["Local", "CalDAV"]`). Avoids "Subscribed" by default.
- `destination.preferred_source_titles`: optional source title preference (e.g., `["iCloud"]` or `["On My Mac"]`).
- `sync.lookback_days` / `sync.lookahead_days`: time window.
- `sync.delete_orphans`: delete mirrored events no longer in source window.
- `runtime.poll_interval_seconds`: only used in looping mode (without `--once`).

See `config.example.json` for a template.

**Google Calendar (stub)**

- A stub sink is provided in `exchanger/google_sink.py`. To enable it you’ll need Google API credentials and to install `google-api-python-client`. This repo doesn’t include OAuth setup.

**Notes and Limitations**

- Access control: macOS privacy requires you to grant Calendar access to Python. If the prompt doesn’t appear, remove Python from System Settings → Privacy & Security → Calendars and re-run.
- Identifiers: The sync relies on a per-event marker stored in the event `URL` and a header line in `notes` on the destination events within the mirror calendar. Don’t manually edit these markers.
- Recurrences/attendees: Recurrence rules and alarms are mirrored; attendees are not managed.
- Assumption: The destination calendar is dedicated to mirrored events to avoid duplicates.

**Troubleshooting**

- No Exchange calendars found: Confirm the Exchange account is added and enabled for Calendars in System Settings, and events appear in the macOS Calendar app.
- Permission denied: Ensure Python has Calendar access in Privacy settings.
- Still stuck? Run with `--debug` and share logs.
