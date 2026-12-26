"""The game's version, and a short fingerprint of its data files, so battle
logs from different builds or balance changes can be told apart."""
import hashlib
import os

VERSION = '0.10'     # bump when a build with gameplay changes goes out

_DATA = os.path.join(os.path.dirname(__file__), '..', 'data')
_hash = None


def data_hash():
    """First 8 hex digits of an MD5 over every data/*.json file."""
    global _hash
    if _hash is None:
        h = hashlib.md5()
        try:
            for name in sorted(os.listdir(_DATA)):
                if name.endswith('.json'):
                    with open(os.path.join(_DATA, name), 'rb') as f:
                        h.update(name.encode() + f.read())
        except OSError:
            pass
        _hash = h.hexdigest()[:8]
    return _hash


def build_tag():
    return 'v{} data {}'.format(VERSION, data_hash())
