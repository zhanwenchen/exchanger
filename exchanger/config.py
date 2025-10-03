import json
import os


def load_config(path: str) -> dict:
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data


def expand_config(cfg: dict) -> dict:
    cfg = dict(cfg)
    # Provide defaults
    cfg.setdefault('source', {})
    cfg.setdefault('destination', {})
    cfg.setdefault('sync', {})
    cfg.setdefault('runtime', {})

    src = cfg['source']
    src.setdefault('type', 'eventkit')
    src.setdefault('calendar_filters', {})
    src['calendar_filters'].setdefault('source_types', ['Exchange'])
    src['calendar_filters'].setdefault('calendar_titles', [])

    dst = cfg['destination']
    dst.setdefault('type', 'apple')
    dst.setdefault('calendar_name', 'Exchanger Mirror')
    dst.setdefault('preferred_source_types', ['Local', 'CalDAV'])
    dst.setdefault('preferred_source_titles', [])

    sync = cfg['sync']
    sync.setdefault('lookback_days', 30)
    sync.setdefault('lookahead_days', 365)
    sync.setdefault('delete_orphans', False)

    run = cfg['runtime']
    run.setdefault('poll_interval_seconds', 300)

    return cfg


def resolve_path(p: str) -> str:
    return os.path.abspath(os.path.expanduser(p))
