"""Star Rewards: chests per world at 9, 18 and 27 stars."""
from engine import gear as G
from engine.data import load

from .game import Screen
from .hub import TAB_H, hero_picker, tab_bar, tip
from .sprites import stone_count
from .widgets import (text_size, ACCENT, BTN, BTN_OFF, DIM, GOLD, GOOD, PANEL, TEXT,
                      Button, cost_text, frame, label, wallet_bar)

MAX_SHOWN_ITEMS = 7


class StarRewardsScreen(Screen):
    def __init__(self, game):
        Screen.__init__(self, game)
        self.choosing = None      # milestone key waiting for a hero pick
        self.result = None        # (title, lines) after a claim
        p = game.profile
        # open on Daily when only daily rewards are waiting
        self.mode = 'daily' if p.daily_ready() and not p.claimable() \
            else 'stars'

    def set_mode(self, mode):
        self.mode = mode
        self.result = None
        self.game.rebuild()

    def daily_claim(self, action, what, hero_id=None):
        got = action()
        if got is not None:
            self.game.save()
            lines = [cost_text(got)]
            if got.get('stones') and hero_id:
                lines.append('{} soul stones for {}'.format(
                    got['stones'], load('heroes')[hero_id]['name']))
            if got.get('team_exp'):
                lines[0] += '   +{} Team EXP'.format(got['team_exp'])
            self.result = ('{} claimed!'.format(what), lines)
        self.game.rebuild()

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
        if got['wallet'].get('stones'):
            lines.append('{} soul stones for {}.'.format(
                got['wallet']['stones'], load('heroes')[hero_id]['name']))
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
        small = text_size(h)
        bar = tab_bar(self, 'Rewards')
        wallet_bar(g, p, w - 30, h - 44, small + 2)
        ready = p.claimable()
        daily = p.daily_ready()
        for i, (mode, text) in enumerate((
                ('stars', 'Star Rewards' + (' ({})'.format(ready) if ready
                                            else '')),
                ('daily', 'Daily' + (' ({})'.format(daily) if daily
                                     else '')))):
            self.buttons.append(Button(
                g, text, (130 + i * 230, h - 44), (220, 48),
                lambda m=mode: self.set_mode(m), font_size=small + 3,
                color=ACCENT if mode == self.mode else BTN))
        if self.mode == 'daily':
            self.build_daily(small, bar)
            return
        label('Earn stars on stages to open these chests. Every new star '
              'also pays gold.', (w / 2, h - 90), g, small, DIM)

        worlds = [wd for wd in load('campaign')['worlds']
                  if p.unlocked(wd['stages'][0]['id'])]
        rows = sum(len(p.milestones(wd['id'])) for wd in worlds)
        top, bot = h - 116, (150 if self.result else 60) + TAB_H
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
                color = TEXT if not done else DIM
                label(text, (x0 + 120, cy), g, small + 1, color,
                      anchor=(0, 0.5))
                if m.get('stones'):
                    sx = x0 + 120 + len(text) * (small + 1) * 0.56 + 18
                    stone_count(g, None, sx, cy, small * 2.2,
                                '{} soul stones (your pick)'.format(
                                    m['stones']), color, small + 1)
                if done:
                    label('Claimed', (x1 - 80, cy), g, small + 1, GOOD,
                          bold=True)
                elif ok:
                    self.buttons.append(Button(
                        g, 'Claim', (x1 - 80, cy), (130, row_h - 26),
                        lambda k=key, c=p.needs_hero(m): self.claim(k, c),
                        font_size=small + 2, color=ACCENT))
                else:
                    label('{} more'.format(m['stars'] -
                                           p.total_stars(wd['id'])),
                          (x1 - 80, cy), g, small, DIM)
                y -= row_h
            y -= 6
        if self.result:
            title, lines = self.result
            label(title, (w / 2, TAB_H + 120), g, small + 6, GOOD, bold=True)
            for i, line in enumerate(lines):
                label(line, (w / 2, TAB_H + 90 - i * 26), g, small, TEXT)
        if self.choosing:
            self.picker()

    def cancel(self):
        self.choosing = None
        self.game.rebuild()

    def picker(self):
        if self.choosing == 'login':
            hero_picker(self, 'Who gets the soul stones?',
                        'Stones belong to one hero and promote them to more '
                        'stars.', self.pick_login, self.cancel, stones=True)
            return
        m = next(m for k, m, _, _ in self.game.profile.milestones(
            self.choosing.split(':')[0]) if k == self.choosing)
        hero_picker(self, 'Who is this chest for?',
                    'They get the soul stones{}.'.format(
                        ', and the gear set has a weapon they can use'
                        if m.get('chest') else ''), self.pick, self.cancel,
                    stones=bool(m.get('stones')))

    def pick_login(self, hero_id):
        self.choosing = None
        self.daily_claim(lambda: self.game.profile.claim_login(hero_id),
                         'Login reward', hero_id)

    def claim_login(self):
        if self.game.profile.login_reward().get('stones'):
            self.choosing = 'login'
            self.result = None
            self.game.rebuild()
        else:
            self.daily_claim(self.game.profile.claim_login, 'Login reward')

    def build_daily(self, small, bar):
        g = self.game
        p = g.profile
        w, h = g.size
        x0, x1 = 40, w - 40
        label('New goals every day. Finish all three for a bonus.',
              (w / 2, h - 90), g, small, DIM)
        y = h - 130
        label("Today's goals", (x0, y), g, small + 4, GOLD, bold=True,
              anchor=(0, 0.5))
        row_h = min(70, (h - 400) / 4)
        y -= 18
        for goal, done, claimed in p.todays_goals():
            cy = y - row_h / 2
            ok = done >= goal['count'] and not claimed
            frame(((x0 + x1) / 2, cy), (x1 - x0, row_h - 8),
                  ACCENT if ok else BTN_OFF, BTN if ok else PANEL, g, width=2)
            label(goal['text'], (x0 + 20, cy), g, small + 2,
                  DIM if claimed else TEXT, anchor=(0, 0.5))
            label('{} / {}'.format(done, goal['count']), (w * 0.55, cy), g,
                  small + 1, GOOD if done >= goal['count'] else DIM)
            label('+{} gems'.format(goal['gems']), (w * 0.70, cy), g,
                  small + 1, GOLD)
            if claimed:
                label('Claimed', (x1 - 80, cy), g, small + 1, GOOD, bold=True)
            else:
                self.buttons.append(Button(
                    g, 'Claim', (x1 - 80, cy), (130, row_h - 24),
                    lambda gid=goal['id']: self.daily_claim(
                        lambda: p.claim_goal(gid), 'Goal'),
                    enabled=ok, font_size=small + 2,
                    color=ACCENT if ok else None))
            y -= row_h
        bonus = load('hub')['daily']['all_done']
        cy = y - row_h / 2
        ready = p.all_done_ready()
        label('All three done:  ' + cost_text(bonus), (x0 + 20, cy), g,
              small + 2, GOLD if ready else DIM, anchor=(0, 0.5))
        if p.daily['all_done']:
            label('Claimed', (x1 - 80, cy), g, small + 1, GOOD, bold=True)
        else:
            self.buttons.append(Button(
                g, 'Claim', (x1 - 80, cy), (130, row_h - 24),
                lambda: self.daily_claim(p.claim_all_done, 'Bonus'),
                enabled=ready, font_size=small + 2,
                color=ACCENT if ready else None))

        # ---- 7-day login track
        y = cy - row_h / 2 - 34
        label('Daily login', (x0, y), g, small + 4, GOLD, bold=True,
              anchor=(0, 0.5))
        days = load('hub')['login']
        gap = 10
        cw = (x1 - x0 - gap * (len(days) - 1)) / len(days)
        ch = min(110, y - 30 - bar - (100 if self.result else 20))
        cy = y - 24 - ch / 2
        today = p.login['day']
        for i, reward in enumerate(days, 1):
            cx = x0 + cw / 2 + (i - 1) * (cw + gap)
            past = i < today or (i == today and p.login['claimed'])
            now = i == today and not p.login['claimed']
            frame((cx, cy), (cw, ch), ACCENT if now else (GOOD if past else
                  BTN_OFF), BTN if now else PANEL, g, width=3 if now else 2)
            label('Day {}'.format(i), (cx, cy + ch * 0.30), g, small,
                  TEXT if now else DIM, bold=now)
            parts = [t for t in cost_text(reward).split('   ') if t]
            if reward.get('stones'):
                parts.append(None)          # the stone line, drawn below
            step = small + 4
            first = cy + ch * 0.06 + (step * 0.5 if len(parts) > 2 else 0)
            for j, part in enumerate(parts[:3]):
                py = first - j * step
                if part is None:
                    text = str(reward['stones'])
                    bs = small * 1.4
                    width = bs + 6 + len(text) * (small - 2) * 0.56
                    stone_count(g, None, cx - width / 2, py, bs, text,
                                DIM if past else TEXT, small - 2)
                else:
                    label(part, (cx, py), g, small - 2,
                          DIM if past else TEXT)
            if past:
                label('✓', (cx, cy - ch * 0.34), g, small + 4, GOOD,
                      bold=True)
            elif now:
                self.buttons.append(Button(
                    g, 'Claim', (cx, cy - ch * 0.32), (cw - 16, 30),
                    self.claim_login,
                    font_size=small - 1, color=ACCENT))
        if self.result:
            title, lines = self.result
            label(title, (w / 2, bar + 76), g, small + 6, GOOD, bold=True)
            for i, line in enumerate(lines[:2]):
                label(line, (w / 2, bar + 46 - i * (small + 8)), g, small,
                      TEXT)
        if self.choosing:
            self.picker()
