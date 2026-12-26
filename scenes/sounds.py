"""Sound effects through Pythonista's sound module (data/sounds.json).
Silent off the iPad, or when the player turns sound off."""
from engine.data import load

try:
    import sound as _sound
except ImportError:            # tests, off the iPad
    _sound = None

enabled = True                 # GameScene sets this from the settings
played = []                    # names played, for tests


def play(moment):
    if not enabled:
        return
    entry = load('sounds').get(moment)
    if not entry or not entry[0]:
        return
    played.append(moment)
    del played[:-50]
    if _sound is None:
        return
    try:
        _sound.play_effect(entry[0], entry[1])
    except Exception:          # an unknown effect name must never stop a fight
        pass
