"""Crestbound (working title). Open this file in Pythonista and tap Run."""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Pythonista keeps imported modules alive between runs. Drop ours so changes
# pulled from GitHub always take effect.
for _name in list(sys.modules):
    if _name.split('.')[0] in ('engine', 'scenes'):
        del sys.modules[_name]

from scene import LANDSCAPE, run  # noqa: E402

from scenes.game import GameScene  # noqa: E402

if __name__ == '__main__':
    run(GameScene(), LANDSCAPE, show_fps=False)
