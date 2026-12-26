"""The full character card: identity, bio, stats, abilities, traits."""
from engine.campaign import exp_to_next
from engine.data import load
from engine.hub import base_power
from engine.units import ROLE_NAMES, hero_stats, playable

from .game import Screen
from .sprites import hero_portrait
from .widgets import (money, hero_stars_text, dot, text_size, ACCENT, DIM, GOLD, GOOD, PANEL, TEXT, Bar, Button,
                      frame, label, paragraph)

STAT_ROWS = [
    ('HP', 'hp', False), ('ATK', 'atk', False), ('MAG', 'mag', False),
    ('DEF', 'def', False), ('RES', 'res', False), ('SPD', 'spd', False),
    ('CRIT Rate', 'crit', True), ('CRIT Damage', 'crit_dmg', True),
    ('Accuracy', 'acc', True), ('Evasion', 'eva', True),
    ('Effect Hit', 'ehit', True), ('Effect Resist', 'eres', True),
    ('Healing Bonus', 'heal_bonus', True),
]
PORTRAIT_TOP = 80        # points from the top of the screen to the portrait
PORTRAIT_SHARE = 0.30    # portrait side as a share of the screen height
PORTRAIT_BORDER = 4      # rarity-coloured frame around the portrait
LOCKED_BORDER = '#3a3846'  # frame of a hero you don't have yet
LOCKED_ALPHA = 0.3         # their figure is faded


class HeroCardScreen(Screen):
    def __init__(self, game, hero_id):
        Screen.__init__(self, game)
        self.hero_id = hero_id

    def build(self):
        g = self.game
        w, h = g.size
        small = text_size(h)
        hid = self.hero_id
        hero = load('heroes')[hid]
        cls = load('classes')[hero['class']]
        rarity = load('rarities')[hero['rarity']]
        p = g.profile
        owned = hid in p.heroes        # else: a preview at level 1
        state = p.heroes.get(hid, {'level': 1, 'exp': 0})
        level = state['level']
        rank = p.rank(hid) if owned else 0
        gear = p.gear_of(hid) if owned else ()

        frame((w / 2, h / 2), (w - 32, h - 32),
              rarity['color'] if owned else LOCKED_BORDER, PANEL, g, width=5)
        self.buttons.append(Button(g, 'Back', (90, h - 50), (120, 44),
                                   g.leave_hero, font_size=small + 3))
        if owned:
            n = len(gear)
            self.buttons.append(Button(g, 'Gear ({}/7)'.format(n),
                                       (250, h - 50), (170, 44),
                                       lambda: g.show_gear(hid),
                                       font_size=small + 3))
            self.buttons.append(Button(g, 'Upgrades', (440, h - 50),
                                       (170, 44),
                                       lambda: g.show_upgrades(hid),
                                       font_size=small + 3))
            if p.better_gear(hid):
                dot(g, (250 + 85 - 6, h - 50 + 22 - 4), small + 4)
            if p.can_upgrade(hid):
                dot(g, (440 + 85 - 6, h - 50 + 22 - 4), small + 4)
        else:
            label('Not yet met  ·  showing level 1 base stats',
                  (180, h - 50), g, small + 1, DIM, anchor=(0, 0.5))

        # ---- left column: identity
        lx, lw = 40, w * 0.30
        mid = lx + lw / 2
        side = min(lw * 0.8, h * PORTRAIT_SHARE)
        center = (mid, h - PORTRAIT_TOP - side / 2)
        b = PORTRAIT_BORDER
        border = frame(center, (side + 2 * b, side + 2 * b), rarity['color'],
                       PANEL, g, width=b)
        if hero_portrait(g, hid, center, side):
            y = h - PORTRAIT_TOP - side - 30
        else:                       # no portrait art yet: animated figure
            for node in border:
                node.remove_from_parent()
            fig = self.figure(g, hid, (mid, h - 186), 124)
            if not owned and fig is not None:
                fig.alpha = LOCKED_ALPHA
            y = h - 205
        label(hero['name'], (mid, y), g, small + 10, TEXT, bold=True)
        label(hero['epithet'], (mid, y - small * 2.0), g, small + 1, DIM)
        label('{} · {}'.format(cls['name'], ROLE_NAMES[cls['role']]),
              (mid, y - small * 4.1), g, small + 3, ACCENT, bold=True)
        stars = p.hero_stars(hid) if owned else \
            load('rewards')['ascension']['start_stars'][hero['rarity']]
        label(rarity['name'] + '  ·  ' + hero_stars_text(stars),
              (mid, y - small * 5.9), g, small + 1, rarity['color'], bold=True)
        y = paragraph(hero['bio'], lx, y - small * 8.2, lw, g, small, TEXT)
        y = paragraph('Class: ' + cls['desc'], lx, y - 8, lw, g, small - 1,
                      DIM)
        cap = p.level_cap()
        y -= 18
        power = p.hero_power(hid) if owned else base_power(hid)
        at_story = owned and level >= p.story_cap()
        label('Level {}{}'.format(level, '  (max for now)' if at_story
                                  else ''), (lx, y), g,
              small + 3, TEXT, bold=True, anchor=(0, 0.5))
        label('Power {}'.format(money(power)), (lx + lw, y), g, small + 3,
              GOLD, bold=True, anchor=(1, 0.5))
        if owned:                   # no EXP for a hero you don't have yet
            y -= 22
            need = exp_to_next(level)
            if at_story:
                text = 'Clear more of the story to level further'
            elif p.held_by_team(hid):
                text = 'EXP {} / {}  ·  raise your Team Level to level ' \
                       'up'.format(state['exp'], need)
            else:
                text = 'EXP {} / {}'.format(state['exp'], need)
            label(text, (lx, y), g, small - 1, DIM, anchor=(0, 0.5))
            Bar(g, lx, y - 16, lw, 8, GOLD).set(
                1 if at_story else state['exp'] / need)

        # ---- middle column: stats
        sx = w * 0.36
        base = hero_stats(hid, level)
        stats = hero_stats(hid, level, gear, rank)
        label('Stats', (sx, h - 110), g, small + 5, TEXT, bold=True,
              anchor=(0, 0.5))
        y = h - 142
        vx = sx + min(190, w * 0.56 - sx - 52)   # value column, leaves room
        for name, key, pct in STAT_ROWS:
            v = stats[key]
            text = '{:.0f}%'.format(v * 100) if pct else str(v)
            color = TEXT if not pct else DIM
            label(name, (sx, y), g, small, color, anchor=(0, 0.5))
            label(text, (vx, y), g, small, TEXT, bold=not pct,
                  anchor=(1, 0.5))
            extra = v - base[key]
            if (pct and extra >= 0.0005) or (not pct and extra > 0):
                label('+{:.1f}%'.format(extra * 100).replace('.0%', '%')
                      if pct else '+{}'.format(extra), (vx + 5, y), g,
                      small - 2, GOOD, anchor=(0, 0.5))
            y -= small * 1.75

        # ---- right column: abilities and traits
        ax, aw = w * 0.56, w * 0.40
        label('Abilities', (ax, h - 110), g, small + 5, TEXT, bold=True,
              anchor=(0, 0.5))
        y = h - 140
        stat = 'MAG' if cls['attack_stat'] == 'mag' else 'ATK'
        label('Attack  (always available)', (ax, y), g, small + 1, TEXT,
              bold=True, anchor=(0, 0.5))
        y = paragraph('80% {} to one enemy. Use it while abilities are on '
                      'cooldown.'.format(stat), ax + 12, y - small * 1.35,
                      aw - 12, g, small - 2, DIM) - 4
        for ab_id, lv in hero['abilities']:
            ab = load('abilities')[ab_id]
            unlocked = level >= lv
            head = '{}  (Lv {})'.format(ab['name'], lv)
            alv = p.ability_level(hid, ab_id) if owned else 1
            if unlocked and playable(ab_id) and alv > 1:
                head = '{}  ·  level {}'.format(ab['name'], alv)
            cd = ab.get('cd')
            if cd and alv >= load('rewards')['ability_levels']['cd_cut_at']:
                cd = max(1, cd - 1)
            if cd:
                head += '  ·  CD {}'.format(cd)
            if unlocked and not playable(ab_id):
                head += '  ·  coming later'
            label(head, (ax, y), g, small + 1, TEXT if unlocked else DIM,
                  bold=unlocked, anchor=(0, 0.5))
            y = paragraph(ab['desc'], ax + 12, y - small * 1.35, aw - 12, g,
                          small - 2, DIM) - 4
        y -= 10
        label('Traits', (ax, y), g, small + 5, TEXT, bold=True,
              anchor=(0, 0.5))
        y -= 30
        for tr_id, lv in hero['traits']:
            tr = load('traits')[tr_id]
            unlocked = level >= lv
            label('{}  (Lv {})'.format(tr['name'], lv), (ax, y), g, small + 1,
                  TEXT if unlocked else DIM, bold=unlocked, anchor=(0, 0.5))
            y = paragraph(tr['desc'], ax + 12, y - small * 1.35, aw - 12, g,
                          small - 2, DIM) - 4
