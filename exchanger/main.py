#!/usr/bin/env python3
import argparse
import json
import os
import sys
import time

from .config import load_config, expand_config
from .sync import run_once


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Exchanger: mirror Exchange events to a sub-calendar")
    ap.add_argument("--config", required=True, help="Path to config.json")
    ap.add_argument("--once", action="store_true", help="Run a single sync and exit")
    ap.add_argument("--debug", action="store_true", help="Enable debug logging")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    cfg = expand_config(load_config(args.config))
    interval = int(cfg["runtime"].get("poll_interval_seconds", 300))

    if args.once:
        created, deleted, seen = run_once(cfg, debug=args.debug)
        print(json.dumps({"created_or_updated": created, "deleted": deleted, "source_seen": seen}))
        return 0

    # Looping daemon style
    while True:
        try:
            created, deleted, seen = run_once(cfg, debug=args.debug)
            print(json.dumps({"created_or_updated": created, "deleted": deleted, "source_seen": seen}))
        except Exception as e:
            print(json.dumps({"error": str(e)}), file=sys.stderr)
        time.sleep(interval)


if __name__ == "__main__":
    raise SystemExit(main())

