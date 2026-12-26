"""Heroes tab: every hero you own, with level, stars, soul stones and power."""
from engine.data import load
from engine.units import ROLE_NAMES

from .game import Screen
from .hub import roster, tab_bar, tip
from .sprites import stone_count
from .widgets import (GOOD, hero_stars_text, ACCENT, BTN, DIM, GOLD, PANEL, TEXT, Button, dot,
                      frame, label, money, text_size, wallet_bar)

COLS = 4


class HeroesScreen(Screen):
    def build(self):
        g = self.game
        p = g.profile
        w, h = g.size
        small = text_size(h)
        bar = tab_bar(self, 'Heroes')
        label('Heroes', (40, h - 44), g, small + 14, TEXT, bold=True,
              anchor=(0, 0.5))
        label('Party power {}'.format(money(p.party_power())),
              (40, h - 82), g, small + 1, GOLD, anchor=(0, 0.5))
        wallet_bar(g, p, w - 30, h - 44, small + 1)
        self.buttons.append(Button(g, 'Change party', (w - 120, h - 86),
                                   (190, 40), g.show_party,
                                   font_size=small))
        heroes = roster(p)
        rows = (len(heroes) + COLS - 1) // COLS
        x0, x1 = 30, w - 30
        y0, y1 = h - 112, bar + 14
        gap = 14
        cw = (x1 - x0 - gap * (COLS - 1)) / COLS
        ch = min(240, (y0 - y1 - gap * (rows - 1)) / max(1, rows))
        rar = load('rarities')
        for i, hid in enumerate(heroes):
            r, c = i // COLS, i % COLS
            cx = x0 + cw / 2 + c * (cw + gap)
            cy = y0 - ch / 2 - r * (ch + gap)
            hd = load('heroes')[hid]
            cls = load('classes')[hd['class']]
            in_party = hid in p.party
            self.buttons.append(Button(g, '', (cx, cy), (cw, ch),
                                       lambda hid=hid: g.show_hero(hid, 'heroes'),
                                       color=BTN if in_party else PANEL))
            frame((cx, cy), (cw, ch), rar[hd['rarity']]['color'],
                  BTN if in_party else PANEL, g, width=3)
            self.figure(g, hid, (cx, cy - ch * 0.02), ch * 0.36)
            stars = p.hero_stars(hid)
            label(hd['name'], (cx, cy - ch * 0.14), g, small + 2, TEXT,
                  bold=True)
            label('{} · {}'.format(cls['name'], ROLE_NAMES[cls['role']]),
                  (cx, cy - ch * 0.25), g, small - 2, DIM)
            label('Lv {}   ·   Power {}'.format(
                p.heroes[hid]['level'], money(p.hero_power(hid))),
                (cx, cy - ch * 0.35), g, small - 1, GOLD)
            label(hero_stars_text(stars), (cx - cw / 2 + 12, cy + ch * 0.40),
                  g, small, GOLD, anchor=(0, 0.5))
            cost = p.ascend_cost(hid)
            stones = p.stones_of(hid)
            text = '{}{}'.format(stones, ' / {}'.format(cost['stones'])
                                 if cost else '')
            bs = small * 2.4
            width = bs + 6 + len(text) * (small - 1) * 0.55
            stone_count(g, hid, cx - width / 2, cy - ch * 0.45, bs, text,
                        GOOD if cost and stones >= cost['stones'] else DIM,
                        small - 1)
            label('In party' if in_party else 'Resting',
                  (cx + cw / 2 - 30, cy + ch * 0.40), g, small - 2,
                  ACCENT if in_party else DIM, bold=in_party,
                  anchor=(1, 0.5))
            if p.needs_attention(hid):
                dot(g, (cx + cw / 2 - 14, cy + ch / 2 - 14), small + 4)
        tip(self, 'heroes', 'Your heroes',
            'Every hero you own is here. Tap one for their card, gear and '
            'upgrades. A red dot means they have an upgrade you can afford '
            'or better gear waiting in the bag.')
