"""Heroes tab: every hero. Yours first (by rarity, then power) with level,
stars, soul stones and power; the rest greyed out."""
from engine.data import load
from engine.hub import base_power
from engine.units import ROLE_NAMES

from .game import Screen
from .hub import tab_bar, tip
from .sprites import stone_count
from .widgets import (GOOD, hero_stars_text, ACCENT, BTN, DIM, GOLD, PANEL, TEXT, Button, dot,
                      frame, label, money, text_size, wallet_bar)

COLS = 4
LOCKED_FILL = '#17151f'      # card of a hero you don't have yet
LOCKED_BORDER = '#3a3846'
LOCKED_ALPHA = 0.3          # their figure is faded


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
        heroes = self.order()
        rows = (len(heroes) + COLS - 1) // COLS
        x0, x1 = 30, w - 30
        y0, y1 = h - 112, bar + 14
        gap = 14
        cw = (x1 - x0 - gap * (COLS - 1)) / COLS
        ch = min(240, (y0 - y1 - gap * (rows - 1)) / max(1, rows))
        for i, hid in enumerate(heroes):
            r, c = i // COLS, i % COLS
            cx = x0 + cw / 2 + c * (cw + gap)
            cy = y0 - ch / 2 - r * (ch + gap)
            if hid in p.heroes:
                self.owned_card(hid, cx, cy, cw, ch, small)
            else:
                self.locked_card(hid, cx, cy, cw, ch, small)
        tip(self, 'heroes', 'Your heroes',
            'Every hero is here: yours first, strongest rarity and power '
            'first, and greyed out the ones you have yet to meet (tap them '
            'for a look at their level 1 card). Tap one of yours for their '
            'card, gear and upgrades. A red dot means they '
            'have an upgrade you can afford or better gear waiting.')

    def order(self):
        """Owned heroes by rarity (highest first) then power, then the
        heroes you don't have yet by rarity then name."""
        p = self.game.profile
        heroes = load('heroes')
        rank = {r: i for i, r in enumerate(load('rarities'))}
        owned = sorted(p.heroes, key=lambda h: (-rank[heroes[h]['rarity']],
                                                -p.hero_power(h), h))
        others = sorted((h for h in heroes if h not in p.heroes),
                        key=lambda h: (-rank[heroes[h]['rarity']],
                                       heroes[h]['name']))
        return owned + others

    def owned_card(self, hid, cx, cy, cw, ch, small):
        g = self.game
        p = g.profile
        hd = load('heroes')[hid]
        cls = load('classes')[hd['class']]
        in_party = hid in p.party
        self.buttons.append(Button(g, '', (cx, cy), (cw, ch),
                                   lambda hid=hid: g.show_hero(hid, 'heroes'),
                                   color=BTN if in_party else PANEL))
        frame((cx, cy), (cw, ch), load('rarities')[hd['rarity']]['color'],
              BTN if in_party else PANEL, g, width=3)
        self.figure(g, hid, (cx, cy - ch * 0.02), ch * 0.36)
        label(hd['name'], (cx, cy - ch * 0.14), g, small + 2, TEXT, bold=True)
        label('{} · {}'.format(cls['name'], ROLE_NAMES[cls['role']]),
              (cx, cy - ch * 0.25), g, small - 2, DIM)
        label('Lv {}   ·   Power {}'.format(
            p.heroes[hid]['level'], money(p.hero_power(hid))),
            (cx, cy - ch * 0.31), g, small - 1, GOLD)
        label(hero_stars_text(p.hero_stars(hid)),
              (cx - cw / 2 + 12, cy + ch * 0.40), g, small, GOLD,
              anchor=(0, 0.5))
        cost = p.ascend_cost(hid)
        stones = p.stones_of(hid)
        text = '{}{}'.format(stones, ' / {}'.format(cost['stones'])
                             if cost else '')
        bs = small * 2.4
        width = bs + 6 + len(text) * (small - 1) * 0.55
        stone_count(g, hid, cx - width / 2, cy - ch * 0.42, bs, text,
                    GOOD if cost and stones >= cost['stones'] else DIM,
                    small - 1)
        label('In party' if in_party else 'Resting',
              (cx + cw / 2 - 30, cy + ch * 0.40), g, small - 2,
              ACCENT if in_party else DIM, bold=in_party, anchor=(1, 0.5))
        if p.needs_attention(hid):
            dot(g, (cx + cw / 2 - 14, cy + ch / 2 - 14), small + 4)

    def locked_card(self, hid, cx, cy, cw, ch, small):
        """A hero you don't have yet: greyed out; tap for a level 1
        preview of their card."""
        g = self.game
        p = g.profile
        hd = load('heroes')[hid]
        cls = load('classes')[hd['class']]
        rarity = load('rarities')[hd['rarity']]
        self.buttons.append(Button(g, '', (cx, cy), (cw, ch),
                                   lambda hid=hid: g.show_hero(hid, 'heroes'),
                                   color=LOCKED_FILL))
        frame((cx, cy), (cw, ch), LOCKED_BORDER, LOCKED_FILL, g, width=3)
        fig = self.figure(g, hid, (cx, cy - ch * 0.02), ch * 0.36)
        if fig is not None:
            fig.alpha = LOCKED_ALPHA
        label(hd['name'], (cx, cy - ch * 0.14), g, small + 2, DIM, bold=True)
        label('{} · {}'.format(cls['name'], ROLE_NAMES[cls['role']]),
              (cx, cy - ch * 0.25), g, small - 2, DIM)
        label('{}  ·  Lv 1  ·  Power {}'.format(rarity['name'],
                                               money(base_power(hid))),
              (cx, cy - ch * 0.31), g, small - 1, DIM)
        start = load('rewards')['ascension']['start_stars'][hd['rarity']]
        label(hero_stars_text(start), (cx - cw / 2 + 12, cy + ch * 0.40), g,
              small, DIM, anchor=(0, 0.5))
        label('Not yet met', (cx + cw / 2 - 30, cy + ch * 0.40), g,
              small - 2, DIM, anchor=(1, 0.5))
        stones = p.stones_of(hid)
        if stones:
            text = '{}'.format(stones)
            bs = small * 2.4
            width = bs + 6 + len(text) * (small - 1) * 0.55
            stone_count(g, hid, cx - width / 2, cy - ch * 0.42, bs, text,
                        DIM, small - 1)
