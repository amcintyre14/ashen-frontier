"""Small building blocks for scene UIs: labels, bars, buttons, text wrap."""
from scene import LabelNode, SpriteNode

FONT = 'Avenir-Medium'
FONT_BOLD = 'Avenir-Heavy'

BG = '#15131d'
PANEL = '#221f2d'
PANEL_HI = '#2c2839'
TEXT = '#f2ede4'
DIM = '#8c8798'
GOOD = '#5fbf6a'
WARN = '#e8c547'
BAD = '#d9534f'

HP_WARN_AT = 0.50         # HP bar turns yellow at or below half
HP_DANGER_AT = 0.25       # and red at or below a quarter


def hp_color(frac):
    if frac <= HP_DANGER_AT:
        return BAD
    if frac <= HP_WARN_AT:
        return WARN
    return GOOD
GOLD = '#f5d76e'
ACCENT = '#e07a4f'
BLUE = '#4f8fe0'
BAR_BG = '#0e0d14'
BTN = '#3a3550'
BTN_OFF = '#2a2735'
SHIELD = '#9fc7ff'


def label(text, pos, parent, size=16, color=TEXT, bold=False,
          anchor=(0.5, 0.5)):
    n = LabelNode(text, font=(FONT_BOLD if bold else FONT, size),
                  position=pos, parent=parent)
    n.color = color
    n.anchor_point = anchor
    return n


def rect(pos, size, color, parent, anchor=(0.5, 0.5)):
    n = SpriteNode(color=color, size=size, position=pos, parent=parent)
    n.anchor_point = anchor
    return n


def frame(center, size, border, fill, parent, width=3):
    """A filled box with a coloured border (two rects)."""
    outer = rect(center, size, border, parent)
    inner = rect(center, (size[0] - 2 * width, size[1] - 2 * width), fill,
                 parent)
    return outer, inner


def wrap(text, width_px, font_size):
    """Split text into lines that fit width_px (approximate)."""
    max_chars = max(8, int(width_px / (font_size * 0.52)))
    lines, line = [], ''
    for word in text.split():
        if line and len(line) + 1 + len(word) > max_chars:
            lines.append(line)
            line = word
        else:
            line = word if not line else line + ' ' + word
    if line:
        lines.append(line)
    return lines


def paragraph(text, x, y, width, parent, size=14, color=TEXT, gap=1.35,
              anchor_x=0.0, max_lines=None):
    """Draw wrapped text with its first line at y. Returns the next free y.
    With max_lines, longer text is cut and ends in '...'."""
    lines = wrap(text, width, size)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip('.,;') + '...'
    for line in lines:
        label(line, (x, y), parent, size, color, anchor=(anchor_x, 0.5))
        y -= size * gap
    return y


class Bar:
    """A horizontal gauge whose left edge sits at (x, y)."""

    def __init__(self, parent, x, y, w, h, color):
        self.w, self.h = w, h
        self.bg = rect((x, y), (w, h), BAR_BG, parent, anchor=(0, 0.5))
        self.fg = rect((x, y), (w, h), color, parent, anchor=(0, 0.5))

    def set(self, frac, color=None):
        frac = max(0.0, min(1.0, frac))
        if frac <= 0:
            self.fg.alpha = 0
        else:
            self.fg.alpha = 1
            self.fg.size = (self.w * frac, self.h)
        if color:
            self.fg.color = color


class Button:
    def __init__(self, parent, text, center, size, callback, enabled=True,
                 font_size=18, color=None):
        self.center = center
        self.size = size
        self.callback = callback
        self.enabled = enabled
        self.bg = rect(center, size, color or (BTN if enabled else BTN_OFF),
                       parent)
        self.text = label(text, center, parent, font_size,
                          TEXT if enabled else DIM)

    def contains(self, p):
        cx, cy = self.center
        w, h = self.size
        return abs(p[0] - cx) <= w / 2 and abs(p[1] - cy) <= h / 2

    def press(self):
        if self.enabled:
            self.callback()
            return True
        return False


def stars_text(n, out_of=3):
    return '★' * n + '☆' * (out_of - n)


def hero_stars_text(n, out_of=5):
    """A hero's promotion stars, e.g. ★★☆☆☆."""
    return '★' * n + '☆' * (out_of - n)


def money(n):
    return '{:,}'.format(int(n))


def cost_text(cost):
    """'🪙 1,200   💎 6' for a cost or reward dict of currencies. Soul
    stones are left out: they belong to a hero, so screens draw them with
    a stone badge instead."""
    from engine.data import load
    r = load('rewards')
    keys = r['currency_order'] + ['arena']
    return '   '.join('{} {}'.format(r['currencies'][k]['icon'], money(cost[k]))
                      for k in keys if cost.get(k))


def wallet_bar(parent, profile, right, y, size):
    """The player's currencies, right-aligned at (right, y)."""
    from engine.data import load
    r = load('rewards')
    text = '    '.join('{} {}'.format(r['currencies'][k]['icon'],
                                     money(profile.wallet[k]))
                       for k in r['currency_order'])
    return label(text, (right, y), parent, size, TEXT, anchor=(1, 0.5))


TEXT_SCALE = 0.0185      # base text size as a share of the screen height


def text_size(h):
    """The base text size every screen builds on (about 14-15 points on an
    11-inch iPad in landscape, larger on a 12.9-inch)."""
    return max(13, int(round(h * TEXT_SCALE)))


DOT = '#e0544b'


def dot(parent, center, size=16):
    """A red notification dot."""
    return label('\u25cf', center, parent, size, DOT)
