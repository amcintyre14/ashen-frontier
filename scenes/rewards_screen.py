"""Star Rewards: chests per world at 9, 18 and 27 stars."""
from engine import gear as G
from engine.data import load

from .game import Screen
from .widgets import (ACCENT, BTN, BTN_OFF, DIM, GOLD, GOOD, PANEL, TEXT,
                      Button, cost_text, frame, label, wallet_bar)

MAX_SHOWN_ITEMS = 7


class StarRewardsScreen(Screen):
    def __init__(self, game):
        Screen.__init__(self, game)
        self.choosing = None      # milestone key waiting for a hero pick
        self.result = None        # (title, lines) after a claim

    def claim(self, key, needs_hero):
        if needs_hero:
            self.choosing = key
            self.result = None
        else:
            self.finish(self.game.profile.claim(key))
        self.game.rebuild()

    def pick(self, hero_id):
        got = self.game.profile.claim(self.choosing, set_for=hero_id)
        self.choosing = None
        self.finish(got, hero_id)
        self.game.rebuild()

    def finish(self, got, hero_id=None):
        if not got:
            return
        self.game.save()
        lines = [cost_text(got['wallet'])]
        items = [self.game.profile.items[i] for i in got['items']]
        if items:
            name = load('heroes')[hero_id]['name']
            rname = load('rarities')[items[0]['rarity']]['name']
            lines.append('{} {} gear set (weapon for {}): {}'.format(
                'An' if rname[0] in 'AEIOU' else 'A', rname, name,
                ', '.join(i['name'] for i in items[:MAX_SHOWN_ITEMS])))
        else:
            pass
        self.result = ('Reward claimed!', lines)

    def build(self):
        g = self.game
        p = g.profile
        w, h = g.size
        small = max(12, int(h * 0.016))
        self.buttons.append(Button(g, 'Back', (80, h - 44), (120, 48),
                                   g.show_home, font_size=small + 3))
        label('Star Rewards', (w / 2, h - 44), g, small + 14, TEXT, bold=True)
        wallet_bar(g, p, w - 30, h - 44, small + 2)
        label('Earn stars on stages to open these chests. Every new star '
              'also pays gold.', (w / 2, h - 78), g, small, DIM)

        worlds = [wd for wd in load('campaign')['worlds']
                  if p.unlocked(wd['stages'][0]['id'])]
        rows = sum(len(p.milestones(wd['id'])) for wd in worlds)
        top, bot = h - 110, 150 if self.result else 60
        row_h = min(86, (top - bot - 30 * len(worlds)) / max(1, rows))
        y = top
        x0, x1 = 40, w - 40
        rar = load('rarities')
        for n, wd in enumerate(load('campaign')['worlds'], 1):
            if wd not in worlds:
                continue
            label('World {}: {}  ·  {} / 27 stars'.format(
                n, wd['name'], p.total_stars(wd['id'])), (x0, y - 10), g,
                small + 3, GOLD, bold=True, anchor=(0, 0.5))
            y -= 30
            for key, m, ok, done in p.milestones(wd['id']):
                cy = y - row_h / 2
                frame(((x0 + x1) / 2, cy), (x1 - x0, row_h - 8),
                      ACCENT if ok and not done else BTN_OFF,
                      BTN if ok and not done else PANEL, g, width=2)
                label('★ {}'.format(m['stars']), (x0 + 20, cy), g, small + 8,
                      GOLD if ok else DIM, bold=True, anchor=(0, 0.5))
                text = cost_text(m)
                if m.get('chest'):
                    text += '   +  {} gear set (7 pieces)'.format(
                        rar[m['chest']]['name'])
                label(text, (x0 + 120, cy), g, small + 1,
                      TEXT if not done else DIM, anchor=(0, 0.5))
                if done:
                    label('Claimed', (x1 - 80, cy), g, small + 1, GOOD,
                          bold=True)
                elif ok:
                    self.buttons.append(Button(
                        g, 'Claim', (x1 - 80, cy), (130, row_h - 26),
                        lambda k=key, c=bool(m.get('chest')): self.claim(k, c),
                        font_size=small + 2, color=ACCENT))
                else:
                    label('{} more'.format(m['stars'] -
                                           p.total_stars(wd['id'])),
                          (x1 - 80, cy), g, small, DIM)
                y -= row_h
            y -= 6
        if self.result:
            title, lines = self.result
            label(title, (w / 2, 120), g, small + 6, GOOD, bold=True)
            for i, line in enumerate(lines):
                label(line, (w / 2, 90 - i * 26), g, small, TEXT)
        if self.choosing:
            self.hero_picker(small)

    def hero_picker(self, small):
        g = self.game
        p = g.profile
        w, h = g.size
        frame((w / 2, h / 2), (w * 0.7, h * 0.6), GOLD, PANEL, g, width=3)
        label('Who is this gear set for?', (w / 2, h / 2 + h * 0.24), g,
              small + 6, TEXT, bold=True)
        label('The weapon will be one they can use. Every piece goes in your '
              'bag.', (w / 2, h / 2 + h * 0.24 - 30), g, small - 1, DIM)
        heroes = list(p.party) + [hid for hid in load('heroes')
                                  if hid in p.heroes and hid not in p.party]
        cols = 4
        bw = (w * 0.7 - 60 - 10 * (cols - 1)) / cols
        for i, hid in enumerate(heroes):
            r, c = i // cols, i % cols
            cx = w / 2 - w * 0.35 + 30 + bw / 2 + c * (bw + 10)
            cy = h / 2 + h * 0.08 - r * 70
            kind = load('gear')['weapon_kinds'][G.class_weapon(hid)]['name']
            self.buttons.append(Button(
                g, '{} ({})'.format(load('heroes')[hid]['name'].split()[0],
                                    kind),
                (cx, cy), (bw, 54), lambda hid=hid: self.pick(hid),
                font_size=small))
        self.buttons.append(Button(g, 'Cancel', (w / 2, h / 2 - h * 0.24),
                                   (160, 44), self.cancel, font_size=small))
        # only the picker's buttons respond while it is open
        self.buttons = self.buttons[-(len(heroes) + 1):]

    def cancel(self):
        self.choosing = None
        self.game.rebuild()
