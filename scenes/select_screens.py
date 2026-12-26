"""Hero cards for picking a starter, story joins and the mega boss recruit."""
from engine.data import load
from engine.units import ROLE_NAMES, hero_role, hero_stats

from .game import Screen
from .widgets import (hero_stars_text, text_size, ACCENT, DIM, PANEL, TEXT, Button, frame, label,
                      paragraph)


def hero_card(parent, hero_id, center, size, level, on_choose, small,
              button_text='Choose', screen=None):
    """A compact hero card with a button under it. Returns the Button."""
    hero = load('heroes')[hero_id]
    cls = load('classes')[hero['class']]
    rarity = load('rarities')[hero['rarity']]
    cx, cy = center
    w, h = size
    frame(center, size, rarity['color'], PANEL, parent, width=4)
    top = cy + h / 2
    left = cx - w / 2 + 18
    if screen is not None:
        screen.figure(parent, hero_id, (cx, top - 104), 94)
    else:
        label(hero['icon'], (cx, top - 58), parent, 64)
    label(hero['name'], (cx, top - 116), parent, small + 6, TEXT, bold=True)
    label(hero['epithet'], (cx, top - 140), parent, small, DIM)
    label('{}  ·  {}'.format(cls['name'], ROLE_NAMES[cls['role']]),
          (cx, top - 168), parent, small + 2, ACCENT, bold=True)
    start = load('rewards')['ascension']['start_stars'][hero['rarity']]
    label(rarity['name'] + '  ·  ' + hero_stars_text(start), (cx, top - 190),
          parent, small, rarity['color'], bold=True)
    y = paragraph(hero['bio'], left, top - 222, w - 36, parent, small, TEXT)

    stats = hero_stats(hero_id, level)
    y -= 8
    rows = [('HP', stats['hp'], 'SPD', stats['spd']),
            ('ATK', stats['atk'], 'MAG', stats['mag']),
            ('DEF', stats['def'], 'RES', stats['res'])]
    for a, av, b, bv in rows:
        label('{} {}'.format(a, av), (left, y), parent, small, DIM,
              anchor=(0, 0.5))
        label('{} {}'.format(b, bv), (cx + 6, y), parent, small, DIM,
              anchor=(0, 0.5))
        y -= small * 1.4

    first = hero['abilities'][0][0]
    ab = load('abilities')[first]
    y -= 6
    label(ab['name'], (left, y), parent, small + 1, TEXT, bold=True,
          anchor=(0, 0.5))
    paragraph(ab['desc'], left, y - small * 1.4, w - 36, parent, small - 1,
              DIM)

    return Button(parent, button_text, (cx, cy - h / 2 + 34), (w - 36, 48),
                  lambda: on_choose(hero_id), font_size=small + 4)


class StarterScreen(Screen):
    def build(self):
        g = self.game
        w, h = g.size
        small = text_size(h)
        label('Choose your first hero', (w / 2, h - 44), g, small + 16,
              TEXT, bold=True)
        label('The others can join you later in the story.',
              (w / 2, h - 80), g, small + 2, DIM)
        ids = [hid for hid, d in load('heroes').items() if d['starter']]
        self._cards(ids, 1, g.choose_starter, small)

    def _cards(self, ids, level, on_choose, small):
        g = self.game
        w, h = g.size
        n = len(ids)
        gap = 16
        cw = min(300, (w - 48 - gap * (n - 1)) / n)
        ch = min(h - 140, 660)
        total = n * cw + (n - 1) * gap
        x0 = (w - total) / 2 + cw / 2
        for i, hid in enumerate(ids):
            self.buttons.append(hero_card(
                g, hid, (x0 + i * (cw + gap), (h - 110) / 2 + 10), (cw, ch),
                level, on_choose, small, screen=self))


class RecruitScreen(StarterScreen):
    def build(self):
        g = self.game
        w, h = g.size
        small = text_size(h)
        title = 'An old friend returns'
        sub = 'Choose one of the heroes you did not start with.'
        label(title, (w / 2, h - 44), g, small + 16, TEXT, bold=True)
        label(sub, (w / 2, h - 80), g, small + 2, DIM)
        level = max(v['level'] for v in g.profile.heroes.values())
        self._cards(g.profile.recruit_options(), level, g.recruit, small)


class JoinScreen(Screen):
    """Announces a story recruit who has just joined the party."""

    def build(self):
        g = self.game
        w, h = g.size
        small = text_size(h)
        hid = g.profile.pending_join
        name = load('heroes')[hid]['name']
        benched = hid not in g.profile.party
        label('{} joins {}!'.format(name, 'your heroes' if benched
                                    else 'your party'),
              (w / 2, h - 44), g, small + 16, TEXT, bold=True)
        label('They join at your strongest hero\'s level.' + (
            ' Your party is full: tap Party on the world screen to bring '
            'them in.' if benched else ''), (w / 2, h - 80), g, small + 2,
            DIM)
        level = g.profile.heroes[hid]['level']
        cw, ch = min(340, w * 0.32), min(h - 140, 660)
        self.buttons.append(hero_card(g, hid, (w / 2, (h - 110) / 2 + 10),
                                      (cw, ch), level, self.done, small,
                                      button_text='Continue', screen=self))

    def done(self, hero_id):
        self.game.profile.pending_join = None
        self.game.save()
        self.game.show_home()
