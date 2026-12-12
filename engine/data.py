"""Loads data/*.json once and caches it."""
import json
import os

DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')

_cache = {}


def load(name):
    if name not in _cache:
        with open(os.path.join(DATA_DIR, name + '.json'), encoding='utf-8') as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            raw = {k: v for k, v in raw.items() if not k.startswith('_')}
        _cache[name] = raw
    return _cache[name]


def clear_cache():
    _cache.clear()
