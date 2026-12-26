"""A hero's upgrades: promotion to more stars (their own soul stones) on
the left, ability levels (tomes) on the right. Both also cost gold."""
from engine.data import load
from engine.units import hero_stats

from .game import Screen
from .sprites import stone_count
from .widgets import (Bar, hero_stars_text, text_size, ACCENT, BTN_OFF, DIM, GOLD, GOOD, PANEL, TEXT, Button,
                      cost_text, frame, label, paragraph, wallet_bar)

PREVIEW_STATS = ('hp', 'atk', 'mag', 'def', 'res', 'spd')


class UpgradeScreen(Screen):
    def __init__(self, game, hero_id):
        Screen.__init__(self, game)
        self.hero_id = hero_id
        self.note = ''

    def ascend(self):
        p = self.game.profile
        if p.ascend(self.hero_id):
            self.note = '{} is now {} stars!'.format(
                load('heroes')[self.hero_id]['name'], p.hero_stars(self.hero_id))
            self.game.save()
        else:
            self.note = 'Not enough to promote yet.'
        self.game.rebuild()

    def level_up(self, ability_id):
        p = self.game.profile
        name = load('abilities')[ability_id]['name']
        if p.level_ability(self.hero_id, ability_id):
            self.note = '{} is now level {}.'.format(
                name, p.ability_level(self.hero_id, ability_id))
            self.game.save()
        else:
            self.note = 'Not enough to level up {} yet.'.format(name)
        self.game.rebuild()

    def build(self):
        g = self.game
        p = g.profile
        w, h = g.size
        small = text_size(h)
        hid = self.hero_id
        hero = load('heroes')[hid]
        rewards = load('rewards')
        rarity = load('rarities')[hero['rarity']]
        frame((w / 2, h / 2), (w - 32, h - 32), rarity['color'], PANEL, g,
              width=5)
        self.buttons.append(Button(g, 'Back', (90, h - 50), (120, 44),
                                   lambda: g.show_hero(hid),
                                   font_size=small + 3))
        label('{}: Upgrades'.format(hero['name']), (w * 0.40, h - 50), g,
              small + 10, TEXT, bold=True)
        wallet_bar(g, p, w - 40, h - 50, small + 1)

        # ---- left: promotion with the hero's own soul stones
        lx, lw = 50, w * 0.36
        asc = rewards['ascension']
        rank = p.rank(hid)
        stars = p.hero_stars(hid)
        label('Promotion', (lx, h - 110), g, small + 5, TEXT, bold=True,
              anchor=(0, 0.5))
        label(hero_stars_text(stars, asc['max_stars']),
              (lx, h - 146), g, small + 12, GOLD, anchor=(0, 0.5))
        label('{} / {} stars  ·  +{:.0f}% to HP, ATK, MAG, DEF, RES and SPD'
              .format(stars, asc['max_stars'],
                      100 * asc['stat_pct_per_star'] * rank),
              (lx, h - 178), g, small, TEXT, anchor=(0, 0.5))
        level = p.heroes[hid]['level']
        now = hero_stats(hid, level, p.gear_of(hid), rank)
        cost = p.ascend_cost(hid)
        have = p.stones_of(hid)
        y = h - 214
        if cost:
            end = stone_count(g, hid, lx, y, small * 2.6,
                              '{} / {}'.format(have, cost['stones']),
                              GOOD if have >= cost['stones'] else TEXT,
                              small + 3)
            label('{} soul stones'.format(hero['name'].split()[0]),
                  (end + 10, y), g, small - 1, DIM, anchor=(0, 0.5))
            Bar(g, lx, y - small * 1.9, lw - 20, 10, GOLD).set(
                min(1, have / float(cost['stones'])))
            y -= small * 1.9 + 30
            after = hero_stats(hid, level, p.gear_of(hid), rank + 1)
            label('At {} stars:'.format(stars + 1), (lx, y), g, small, DIM,
                  anchor=(0, 0.5))
            y -= 26
            for i, s_ in enumerate(PREVIEW_STATS):
                col, row = i % 2, i // 2
                label('{}  {} → {}'.format(s_.upper(), now[s_], after[s_]),
                      (lx + col * lw / 2, y - row * 24), g, small, GOOD,
                      anchor=(0, 0.5))
            y -= 24 * 3 + 16
            label('Cost: {}  +  {} of {}\'s soul stones'.format(
                cost_text(cost), cost['stones'], hero['name'].split()[0]),
                (lx, y), g, small + 1, TEXT, anchor=(0, 0.5))
            y -= 44
            ok = p.can_ascend(hid)
            self.buttons.append(Button(
                g, 'Promote', (lx + 90, y), (180, 50), self.ascend,
                enabled=ok, font_size=small + 3, color=ACCENT if ok else None))
        else:
            label('5 stars: fully promoted.', (lx, y), g, small + 1, GOOD,
                  anchor=(0, 0.5))
            if have:
                stone_count(g, hid, lx, y - 34, small * 2.2,
                            '{} spare'.format(have), DIM, small)
            y -= 40
        paragraph('Soul stones belong to one hero. Boss stages drop them, '
                  'one hero each (see the stage panel). Star chests and the '
                  'login track give stones for a hero you pick, and the shop '
                  'sells single stones for a few heroes each day.',
                  lx, y - 46, lw, g, small - 2, DIM)

        # ---- right: ability levels
        ax, aw = w * 0.45, w * 0.51
        cfg = rewards['ability_levels']
        label('Ability levels', (ax, h - 110), g, small + 5, TEXT, bold=True,
              anchor=(0, 0.5))
        label('Each level +{:.0f}% damage and healing; level {} also cuts '
              'the cooldown by 1.'.format(100 * cfg['power_per_level'],
                                          cfg['cd_cut_at']),
              (ax, h - 138), g, small - 1, DIM, anchor=(0, 0.5))
        abilities = p.upgradable_abilities(hid)
        row_h = min(92, (h - 170 - 90) / max(4, len(abilities)))
        y = h - 160
        for a in abilities:
            ab = load('abilities')[a]
            lv = p.ability_level(hid, a)
            cy = y - row_h / 2
            frame((ax + aw / 2, cy), (aw, row_h - 8), BTN_OFF, PANEL, g,
                  width=1)
            label(ab['name'], (ax + 14, cy + row_h * 0.18), g, small + 2,
                  TEXT, bold=True, anchor=(0, 0.5))
            pips = '●' * lv + '○' * (cfg['max'] - lv)
            label('Lv {} {}  ·  +{:.0f}% power{}'.format(
                lv, pips, 100 * cfg['power_per_level'] * (lv - 1),
                '  ·  CD -1' if lv >= cfg['cd_cut_at'] else ''),
                (ax + 14, cy - row_h * 0.16), g, small - 1, GOLD,
                anchor=(0, 0.5))
            cost = p.ability_cost(hid, a)
            if cost:
                label(cost_text(cost), (ax + aw - 160, cy), g, small - 1,
                      TEXT, anchor=(1, 0.5))
                ok = p.can_afford(cost)
                self.buttons.append(Button(
                    g, 'Level up', (ax + aw - 78, cy), (130, row_h - 30),
                    lambda a=a: self.level_up(a), enabled=ok,
                    font_size=small, color=ACCENT if ok else None))
            else:
                label('Max level', (ax + aw - 78, cy), g, small, GOOD,
                      bold=True)
            y -= row_h
        if self.note:
            label(self.note, (w / 2, 50), g, small + 2, GOLD)
