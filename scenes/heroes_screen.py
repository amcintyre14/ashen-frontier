"""Heroes tab: every hero you own, with level, rank and power."""
from engine.data import load
from engine.units import ROLE_NAMES

from .game import Screen
from .hub import roster, tab_bar, tip
from .widgets import (ACCENT, BTN, DIM, GOLD, PANEL, TEXT, Button, dot,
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
            rank = p.rank(hid)
            label(hd['name'], (cx, cy - ch * 0.14), g, small + 2, TEXT,
                  bold=True)
            label('{} · {}'.format(cls['name'], ROLE_NAMES[cls['role']]),
                  (cx, cy - ch * 0.25), g, small - 2, DIM)
            label('Lv {}{}   ·   Power {}'.format(
                p.heroes[hid]['level'], '  ' + '✦' * rank if rank else '',
                money(p.hero_power(hid))), (cx, cy - ch * 0.37), g,
                small - 1, GOLD)
            label('In party' if in_party else 'Resting',
                  (cx, cy + ch * 0.40), g, small - 2,
                  ACCENT if in_party else DIM, bold=in_party)
            if p.needs_attention(hid):
                dot(g, (cx + cw / 2 - 14, cy + ch / 2 - 14), small + 4)
        tip(self, 'heroes', 'Your heroes',
            'Every hero you own is here. Tap one for their card, gear and '
            'upgrades. A red dot means they have an upgrade you can afford '
            'or better gear waiting in the bag.')
