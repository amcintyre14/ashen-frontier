"""Choose who fights: tap heroes to move them in or out of the party."""
from engine.campaign import PARTY_SIZE
from engine.data import load
from engine.units import ROLE_NAMES

from .game import Screen
from .widgets import text_size, ACCENT, BTN, DIM, GOLD, PANEL, TEXT, Button, frame, label

COLS = 4                 # hero cards per row


class PartyScreen(Screen):
    def __init__(self, game):
        Screen.__init__(self, game)
        self.note = ''

    def toggle(self, hero_id):
        p = self.game.profile
        party = list(p.party)
        if hero_id in party:
            if len(party) == 1:
                self.note = 'Your party needs at least one hero.'
            else:
                party.remove(hero_id)
                self.note = ''
        elif len(party) >= PARTY_SIZE:
            self.note = ('The party is full ({} heroes). Tap a hero in the '
                         'party to take them out first.'.format(PARTY_SIZE))
        else:
            party.append(hero_id)
            self.note = ''
        p.set_party(party)
        self.game.save()
        self.game.rebuild()

    def build(self):
        g = self.game
        p = g.profile
        w, h = g.size
        small = text_size(h)
        heroes, classes = load('heroes'), load('classes')
        rarities = load('rarities')

        self.buttons.append(Button(g, 'Done', (80, h - 44), (120, 48),
                                   g.show_home, font_size=small + 3))
        label('Party', (w / 2, h - 44), g, small + 14, TEXT, bold=True)
        label('Tap heroes to move them in or out. Up to {} fight; only they '
              'earn EXP.'.format(PARTY_SIZE), (w / 2, h - 78), g, small + 1,
              DIM)

        owned = list(p.party) + [hid for hid in heroes
                                 if hid in p.heroes and hid not in p.party]
        rows = (len(owned) + COLS - 1) // COLS
        x0, x1 = 30, w - 30
        top, bot = h - 110, 70
        gap = 14
        cw = (x1 - x0 - gap * (COLS - 1)) / COLS
        ch = min(220, (top - bot - gap * (rows - 1)) / max(1, rows))
        for i, hid in enumerate(owned):
            r, c = i // COLS, i % COLS
            cx = x0 + cw / 2 + c * (cw + gap)
            cy = top - ch / 2 - r * (ch + gap)
            hd = heroes[hid]
            cls = classes[hd['class']]
            in_party = hid in p.party
            self.buttons.append(Button(g, '', (cx, cy), (cw, ch),
                                       lambda hid=hid: self.toggle(hid),
                                       color=BTN if in_party else PANEL))
            frame((cx, cy), (cw, ch), rarities[hd['rarity']]['color'],
                  BTN if in_party else PANEL, g, width=3)
            self.figure(g, hid, (cx, cy - ch * 0.14), ch * 0.42)
            label(hd['name'], (cx, cy - ch * 0.22), g, small + 3,
                  TEXT if in_party else DIM, bold=True)
            label('{} · {} · Lv {}'.format(cls['name'],
                                           ROLE_NAMES[cls['role']],
                                           p.heroes[hid]['level']),
                  (cx, cy - ch * 0.34), g, small - 2, DIM)
            if in_party:
                label('In party · {}'.format(p.party.index(hid) + 1),
                      (cx, cy + ch * 0.40), g, small, ACCENT, bold=True)
            else:
                label('Resting', (cx, cy + ch * 0.40), g, small - 1, DIM)
        if self.note:
            label(self.note, (w / 2, 40), g, small + 1, GOLD)
