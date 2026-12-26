"""Pieces shared by the hub screens: the tab bar along the bottom, a hero
picker, and one-time tips."""
from engine import gear as G
from engine.data import load

from .widgets import (ACCENT, BTN, DIM, GOLD, PANEL, TEXT, Button, dot,
                      frame, label, paragraph, rect, text_size)

TAB_H = 64               # height of the tab bar
TABS = ('Campaign', 'Heroes', 'Bag', 'Arena', 'Shop', 'Rewards')


def tab_bar(screen, active):
    """Draw the tab bar and add its buttons to the screen. Returns its
    height, so the screen can keep its content above it."""
    g = screen.game
    p = g.profile
    w, h = g.size
    small = text_size(h)
    rect((w / 2, TAB_H / 2), (w, TAB_H), PANEL, g)
    targets = {'Campaign': g.show_home, 'Heroes': g.show_heroes,
               'Bag': g.show_bag, 'Arena': g.show_arena,
               'Shop': g.show_shop,
               'Rewards': g.show_rewards}
    badge = {'Heroes': any(p.needs_attention(hid) for hid in p.heroes),
             'Rewards': p.claimable() + p.daily_ready() > 0,
             'Arena': p.arena_open() and p.arena_fights_left() > 0}
    help_w = 70
    tw = (w - help_w - 16) / len(TABS)
    for i, name in enumerate(TABS):
        cx = 8 + tw / 2 + i * tw
        on = name == active
        screen.buttons.append(Button(
            g, name, (cx, TAB_H / 2), (tw - 8, TAB_H - 14),
            targets[name], font_size=small + 2,
            color=ACCENT if on else BTN))
        if badge.get(name) and not on:
            dot(g, (cx + tw / 2 - 14, TAB_H - 14), small + 4)
    screen.buttons.append(Button(g, '?', (w - help_w / 2 - 6, TAB_H / 2),
                                 (help_w - 8, TAB_H - 14), g.show_help,
                                 font_size=small + 8))
    return TAB_H


def roster(profile):
    """Every owned hero: the party first, then resting heroes."""
    return list(profile.party) + [h for h in load('heroes')
                                  if h in profile.heroes
                                  and h not in profile.party]


def hero_picker(screen, title, subtitle, on_pick, on_cancel, stones=False):
    """A modal: pick a hero (their weapon kind is shown; with stones, their
    soul stone and how many they have). While it is open only its buttons
    respond."""
    g = screen.game
    w, h = g.size
    small = text_size(h)
    shade = rect((w / 2, h / 2), (w, h), '#000000', g)
    shade.alpha = 0.55
    frame((w / 2, h / 2), (w * 0.72, h * 0.62), GOLD, PANEL, g, width=3)
    label(title, (w / 2, h / 2 + h * 0.25), g, small + 6, TEXT, bold=True)
    label(subtitle, (w / 2, h / 2 + h * 0.25 - 32), g, small - 1, DIM)
    heroes = roster(g.profile)
    cols = 4
    bw = (w * 0.72 - 60 - 10 * (cols - 1)) / cols
    buttons = []
    for i, hid in enumerate(heroes):
        r, c = i // cols, i % cols
        cx = w / 2 - w * 0.36 + 30 + bw / 2 + c * (bw + 10)
        cy = h / 2 + h * 0.10 - r * 66
        kind = load('gear')['weapon_kinds'][G.class_weapon(hid)]['name']
        first = load('heroes')[hid]['name'].split()[0]
        text = ('     {}  {}'.format(first, g.profile.stones_of(hid)) if stones
                else '{} ({})'.format(first, kind))
        buttons.append(Button(g, text, (cx, cy), (bw, 54),
                              lambda hid=hid: on_pick(hid),
                              font_size=small - 1))
        if stones:
            from .sprites import stone_badge
            stone_badge(g, hid, (cx - bw / 2 + 28, cy), 44)
    buttons.append(Button(g, 'Cancel', (w / 2, h / 2 - h * 0.25),
                          (160, 44), on_cancel, font_size=small))
    screen.buttons = buttons


def tip(screen, tip_id, title, text):
    """Show a one-time tip over the screen (once per save). Returns True if
    it was shown; only its OK button responds while it is up."""
    g = screen.game
    p = g.profile
    if p is None or tip_id in p.tips:
        return False
    w, h = g.size
    small = text_size(h)
    shade = rect((w / 2, h / 2), (w, h), '#000000', g)
    shade.alpha = 0.55
    bw, bh = min(620, w * 0.7), h * 0.34
    frame((w / 2, h / 2), (bw, bh), ACCENT, PANEL, g, width=3)
    label(title, (w / 2, h / 2 + bh / 2 - 40), g, small + 6, TEXT, bold=True)
    paragraph(text, w / 2 - bw / 2 + 30, h / 2 + bh / 2 - 84, bw - 60, g,
              small + 1, TEXT)

    def ok():
        p.tip_seen(tip_id)
        g.save()
        g.rebuild()

    screen.buttons = [Button(g, 'Got it', (w / 2, h / 2 - bh / 2 + 40),
                             (180, 48), ok, font_size=small + 2,
                             color=ACCENT)]
    return True
