"""The world map: stages with stars on the left, your party on the right."""
from engine.campaign import PARTY_SIZE, all_stages, exp_to_next, world_of
from engine.data import load
from engine.units import ROLE_NAMES, hero_role

from .game import Screen
from .hub import TAB_H, tab_bar, tip
from .sprites import stone_count
from .widgets import (BAD, paragraph, cost_text, money, GOOD, dot, text_size, ACCENT, BTN, BTN_OFF, DIM, GOLD, PANEL, TEXT, Bar,
                      Button, frame, label, rect, stars_text, wallet_bar)


POWER_COLORS = {'good': '#5fc46a', 'close': '#e8c547', 'low': '#e0544b'}
POWER_WORDS = {'good': 'Ready', 'close': 'Close', 'low': 'Risky'}


class WorldScreen(Screen):
    def __init__(self, game):
        Screen.__init__(self, game)
        self.panel = None         # stage id whose panel is open
        self.swept = None         # last sweep summary

    def open_panel(self, stage_id):
        self.panel = stage_id
        self.swept = None
        self.game.rebuild()

    def close_panel(self):
        self.panel = None
        self.game.rebuild()

    def do_sweep(self):
        got = self.game.profile.sweep(self.panel)
        if got:
            self.swept = got
            self.game.save()
        self.game.rebuild()

    def build(self):
        g = self.game
        p = g.profile
        w, h = g.size
        small = text_size(h)
        worlds = load('campaign')['worlds']
        # Worlds you can open: every world whose first stage is unlocked.
        open_worlds = [i for i, wd in enumerate(worlds)
                       if p.unlocked(wd['stages'][0]['id'])]
        current = p.next_stage()
        here = (worlds.index(world_of(current)) if current
                else open_worlds[-1])
        index = getattr(g, 'world_view', None)
        if index not in open_worlds or getattr(g, 'world_here', here) != here:
            index = here               # progress moved on: show the new world
        g.world_here = here
        g.world_view = index
        world = worlds[index]
        stages = [s for s in all_stages() if s in world['stages']]

        bar = tab_bar(self, 'Campaign')
        self.buttons.append(Button(g, 'Menu', (80, h - 44), (120, 48),
                                   g.show_title, font_size=small + 3))
        label('World {}: {}'.format(index + 1, world['name']),
              (w * 0.33, h - 44), g, small + 14, TEXT, bold=True)
        label('{} / {} stars'.format(p.total_stars(world['id']),
                                     3 * len(stages)),
              (w * 0.33, h - 78), g, small + 2, GOLD)
        if len(worlds) > 1:
            self.buttons.append(Button(
                g, '< World', (w * 0.33 - 175, h - 80), (110, 34),
                lambda: g.show_world(index - 1), enabled=index - 1 in
                open_worlds, font_size=small))
            self.buttons.append(Button(
                g, 'World >', (w * 0.33 + 175, h - 80), (110, 34),
                lambda: g.show_world(index + 1), enabled=index + 1 in
                open_worlds, font_size=small))

        # ---- stage grid: 3 rows of 3, each row ends in a boss
        gx0, gx1 = 24, w * 0.64
        gtop, gbot = h - 110, bar + 14
        cols, rows = 3, (len(stages) + 2) // 3
        gap = 14
        bw = (gx1 - gx0 - gap * (cols - 1)) / cols
        bh = min(150, (gtop - gbot - gap * (rows - 1)) / rows)
        for i, st in enumerate(stages):
            r, c = i // cols, i % cols
            cx = gx0 + bw / 2 + c * (bw + gap)
            cy = gtop - bh / 2 - r * (bh + gap)
            unlocked = p.unlocked(st['id'])
            best = p.stars.get(st['id'], 0)
            boss = st.get('boss')
            mega = boss and i == len(stages) - 1
            color = BTN if unlocked else BTN_OFF
            btn = Button(g, '', (cx, cy), (bw, bh),
                         lambda sid=st['id']: self.open_panel(sid),
                         enabled=unlocked, color=color)
            self.buttons.append(btn)
            if boss and unlocked:
                frame((cx, cy), (bw, bh), ACCENT, color, g, width=3)
            label(st['id'], (cx, cy + bh * 0.25), g, small + 10,
                  TEXT if unlocked else DIM, bold=True)
            label(st.get('name', ''), (cx, cy + bh * 0.05), g, small,
                  TEXT if unlocked else DIM)
            tag = 'MEGA BOSS' if mega else ('BOSS' if boss else '')
            if tag:
                label(tag, (cx - bw / 2 + 12, cy + bh / 2 - 16), g, small - 2,
                      ACCENT if unlocked else DIM, bold=True,
                      anchor=(0, 0.5))
            label(stars_text(best), (cx, cy - bh * 0.16), g, small + 8,
                  GOLD if best else DIM)
            if unlocked:
                have, need, verdict = p.power_check(st['id'])
                label('Lv {}  ·  Power {}'.format(st['level'], money(need)),
                      (cx, cy - bh * 0.36), g, small - 1,
                      POWER_COLORS[verdict])
            else:
                label('Locked', (cx, cy - bh * 0.36), g, small - 1, DIM)

        # ---- wallet and the Team Level / Stamina panel, top right
        px0, px1 = w * 0.67, w - 24
        wallet_bar(g, p, px1, h - 30, small + 1)
        self.team_strip(px0, px1, h - 72, small)

        # ---- party panel (below the rewards button)
        ptop = gtop - 26
        rect(((px0 + px1) / 2, (ptop + 34 + gbot) / 2),
             (px1 - px0, ptop + 34 - gbot), PANEL, g)
        label('Your party', ((px0 + px1) / 2, ptop + 8), g, small + 6, TEXT,
              bold=True)
        if len(p.heroes) > 1:
            self.buttons.append(Button(g, 'Party', (px1 - 52, ptop + 8),
                                       (88, 38), g.show_party,
                                       font_size=small + 1))
        label('Party power {}  ·  tap a hero for their card'.format(
            money(p.party_power())), ((px0 + px1) / 2, ptop - 18),
            g, small - 1, GOLD)
        heroes = load('heroes')
        rarities = load('rarities')
        row_h = min(120, (ptop - 50 - gbot - 36) / PARTY_SIZE)
        for i, hid in enumerate(p.party):
            hd = heroes[hid]
            state = p.heroes[hid]
            cy = ptop - 50 - row_h * (i + 0.5)
            cx = (px0 + px1) / 2
            card = Button(g, '', (cx, cy), (px1 - px0 - 20, row_h - 10),
                          lambda hid=hid: g.show_hero(hid))
            self.buttons.append(card)
            frame((cx, cy), (px1 - px0 - 20, row_h - 10),
                  rarities[hd['rarity']]['color'], BTN, g, width=3)
            if p.needs_attention(hid):
                dot(g, (px1 - 22, cy + (row_h - 10) / 2 - 2), small + 4)
            lx = px0 + 22
            self.figure(g, hid, (lx + 20, cy - row_h / 2 + 12), 66)
            label(hd['name'], (lx + 60, cy + 20), g, small + 3, TEXT,
                  bold=True, anchor=(0, 0.5))
            cls = load('classes')[hd['class']]
            label('{} · {}'.format(cls['name'], ROLE_NAMES[cls['role']]),
                  (lx + 60, cy), g, small - 1, DIM, anchor=(0, 0.5))
            lvl = state['level']
            if lvl >= p.story_cap() or p.held_by_team(hid):
                # no EXP bar to fill: say why instead
                label('Lv {}  ·  {}'.format(lvl, 'Team Level cap'
                                            if p.held_by_team(hid)
                                            else 'Max level'),
                      (lx + 60, cy - 20),
                      g, small, GOLD, bold=True, anchor=(0, 0.5))
            else:
                label('Lv {}'.format(lvl), (lx + 60, cy - 20), g, small,
                      TEXT, anchor=(0, 0.5))
                bar_w = px1 - lx - 150
                b = Bar(g, lx + 130, cy - 20, bar_w, 8, GOLD)
                b.set(state['exp'] / exp_to_next(lvl))
        resting = len(p.heroes) - len(p.party)
        room = PARTY_SIZE - len(p.party)
        if room and resting:
            label('{} hero{} resting: tap Party to bring them in.'.format(
                resting, '' if resting == 1 else 'es'),
                ((px0 + px1) / 2, gbot + 18), g, small - 1, DIM)
        elif room:
            label('Room for {} more hero{}: they join through the story.'
                  .format(room, '' if room == 1 else 'es'),
                ((px0 + px1) / 2, gbot + 18), g, small - 1, DIM)
        elif resting:
            label('{} hero{} resting (tap Party to swap).'.format(
                resting, '' if resting == 1 else 'es'),
                ((px0 + px1) / 2, gbot + 18), g, small - 1, DIM)
        if getattr(self, 'team_open', False):
            self.team_panel(small)
        elif self.panel:
            self.stage_panel(small)
        else:
            tip(self, 'campaign', 'Welcome to the frontier',
                'Tap a stage to see its foes and rewards. The power number '
                'is what the stage asks for: green means your party is '
                'ready, yellow close, red risky. Clear a stage with no one '
                'falling for 3 stars; 3-star stages can be swept.')

    def team_strip(self, x0, x1, cy, small):
        """Team Level with its EXP bar, and Stamina; tap for details."""
        from engine.team import team_exp_to_next
        g = self.game
        p = g.profile
        self.buttons.append(Button(g, '', ((x0 + x1) / 2, cy), (x1 - x0, 40),
                                   self.open_team, color=PANEL))
        label('Team Lv {}'.format(p.team_level), (x0 + 10, cy + 6), g,
              small + 1, GOLD, bold=True, anchor=(0, 0.5))
        bar_w = (x1 - x0) * 0.36
        Bar(g, x0 + 10, cy - 12, bar_w, 6, GOLD).set(
            p.team['exp'] / float(team_exp_to_next(p.team_level)))
        stamina, top = p.stamina(), p.max_stamina()
        label('⚡ {} / {}'.format(stamina, top), (x1 - 10, cy), g, small + 2,
              TEXT if stamina >= 6 else BAD, bold=True, anchor=(1, 0.5))

    def open_team(self):
        self.team_open = True
        self.game.rebuild()

    def close_team(self):
        self.team_open = False
        self.game.rebuild()

    def refill(self):
        if self.game.profile.refill_stamina():
            self.game.save()
        self.game.rebuild()

    def team_panel(self, small):
        """Team Level details, Stamina refills and the modes it opens."""
        from engine.team import cfg as team_cfg, team_exp_to_next
        g = self.game
        p = g.profile
        w, h = g.size
        c = team_cfg()
        shade = rect((w / 2, h / 2), (w, h), '#000000', g)
        shade.alpha = 0.55
        pw, ph = min(700, w * 0.7), h * 0.66
        cx, cy = w / 2, h / 2 + TAB_H / 3
        top = cy + ph / 2
        x0 = cx - pw / 2 + 30
        frame((cx, cy), (pw, ph), GOLD, PANEL, g, width=3)
        label('Team Level {}'.format(p.team_level), (cx, top - 36), g,
              small + 10, TEXT, bold=True)
        need = team_exp_to_next(p.team_level)
        label('Team EXP {} / {}'.format(p.team['exp'], need), (x0, top - 76),
              g, small, DIM, anchor=(0, 0.5))
        Bar(g, x0, top - 96, pw - 60, 8, GOLD).set(p.team['exp'] / float(need))
        y = top - 126
        for line in ('Heroes can never be a higher level than your Team '
                     'Level (now {}).'.format(p.team_level),
                     'Team EXP comes from Stamina spent on stages (1 per '
                     'Stamina) and from daily goals.'):
            y = paragraph(line, x0, y, pw - 60, g, small, TEXT) - 6
        st = c['stamina']
        wait = p.next_stamina_in()
        label('⚡ Stamina {} / {}'.format(p.stamina(), p.max_stamina()),
              (x0, y - 12), g, small + 3, GOLD, bold=True, anchor=(0, 0.5))
        label('+1 every {} min{}'.format(
            st['regen_minutes'], '  ·  next in {}:{:02d}'.format(
                wait // 60, wait % 60) if wait else '  ·  full'),
            (x0, y - 40), g, small - 1, DIM, anchor=(0, 0.5))
        label('World 1 stages cost {w1}, World 2 stages {w2}; a defeat costs '
              '{d}.'.format(d=st['defeat_cost'], **c['stage_cost']),
              (x0, y - 64), g, small - 1, DIM, anchor=(0, 0.5))
        y -= 100
        label('Opens at Team Level', (x0, y), g, small + 2, TEXT, bold=True,
              anchor=(0, 0.5))
        y -= small + 14
        for u in c['unlocks']:
            done = p.team_level >= u['level']
            text = '{}  {}'.format(u['level'], u['name'])
            note = ('open' if done and u['ready'] else
                    'coming later' if not u['ready'] else
                    '{} more levels'.format(u['level'] - p.team_level))
            label(text, (x0 + 10, y), g, small, GOOD if done and u['ready']
                  else TEXT, anchor=(0, 0.5))
            label(note, (x0 + 260, y), g, small - 1, DIM, anchor=(0, 0.5))
            y -= small + 10
        by = cy - ph / 2 + 40
        left = p.refills_left()
        r = st['refill']
        ok = p.can_refill()
        self.buttons = [
            Button(g, 'Close', (cx - pw * 0.28, by), (150, 48),
                   self.close_team, font_size=small + 2),
            Button(g, 'Refill +{} ({})'.format(r['amount'], cost_text(
                {'gems': r['gems']})) if left else 'No refills left today',
                   (cx + pw * 0.18, by), (pw * 0.46, 48), self.refill,
                   enabled=ok, font_size=small, color=ACCENT if ok else None)]

    def stage_panel(self, small):
        """The stage's details over the map: foes, rewards, Start, Sweep."""
        from engine.campaign import stage
        g = self.game
        p = g.profile
        w, h = g.size
        st = stage(self.panel)
        shade = rect((w / 2, h / 2), (w, h), '#000000', g)
        shade.alpha = 0.55
        pw, ph = min(760, w * 0.72), h * 0.62
        cx, cy = w / 2, h / 2 + TAB_H / 3
        top = cy + ph / 2
        frame((cx, cy), (pw, ph), ACCENT if st.get('boss') else GOLD, PANEL,
              g, width=3)
        label('{}  {}'.format(st['id'], st.get('name', '')),
              (cx, top - 36), g, small + 10, TEXT, bold=True)
        best = p.stars.get(st['id'], 0)
        label(stars_text(best), (cx, top - 72), g, small + 8,
              GOLD if best else DIM)
        have, need, verdict = p.power_check(st['id'])
        label('Your power {}   ·   Recommended {}   ·   {}'.format(
            money(have), money(need), POWER_WORDS[verdict]),
            (cx, top - 104), g, small + 1, POWER_COLORS[verdict], bold=True)
        # foes by wave
        enemies = load('enemies')
        x0 = cx - pw / 2 + 30
        y = top - 140
        for i, wave in enumerate(st['waves'], 1):
            names = {}
            for spec in wave:     # [enemy id, level] or [.., 'elite']
                eid, lvl = spec[0], spec[1]
                elite = len(spec) > 2 and spec[2] == 'elite'
                key = (('Elite ' if elite else '') + enemies[eid]['name'],
                       lvl)
                names[key] = names.get(key, 0) + 1
            text = ',  '.join('{}{} Lv {}'.format(
                '{}x '.format(n) if n > 1 else '', name, lvl)
                for (name, lvl), n in names.items())
            label('Wave {}{}:'.format(i, ' (boss)' if st.get('boss') and
                                      i == len(st['waves']) else ''),
                  (x0, y), g, small, GOLD, anchor=(0, 0.5))
            label(text, (x0 + small * 8, y), g, small, TEXT, anchor=(0, 0.5))
            y -= small + 12
        y -= 6
        label('Win: {} EXP for each hero, gold, and a chance of gear'.format(
            st['exp']), (x0, y), g, small, DIM, anchor=(0, 0.5))
        y -= small + 10
        stones = p.stone_heroes(st['id'])
        if stones:
            y -= 6
            label('Soul stone:', (x0, y), g, small, GOLD, anchor=(0, 0.5))
            x = x0 + small * 6.5
            for hid in stones:
                first = load('heroes')[hid]['name'].split()[0]
                owned = hid in p.heroes
                stone_count(g, hid, x, y, small * 2.2,
                            '{} ({:.0f}% chance per win)'.format(
                                first, 100 * p.stone_chance(hid)) if owned
                            else first + ' (once they join you)',
                            TEXT if owned else DIM, small)
            y -= small + 14
        if best < 3:
            label('New stars pay gold. Clear with nobody falling for 3 stars.',
                  (x0, y), g, small, DIM, anchor=(0, 0.5))
        if self.swept:
            s = self.swept
            bits = ['+{} EXP'.format(s['exp'])]
            if s['wallet']:
                bits.append(cost_text(s['wallet']))
            bits += [p.items[i]['name'] for i in s['loot'] if i in p.items]
            if s.get('team'):
                bits.append('+{} Team EXP'.format(s['team']['exp']))
            if s['levels'] or (s.get('team') or {}).get('levels'):
                bits.append('Level up!')
            label('Swept!  ' + '   '.join(bits)[:110], (cx, y - small - 14),
                  g, small, GOOD, bold=True)
            x = x0
            for hid, n in s.get('stones', {}).items():
                x = stone_count(g, hid, x, y - small * 3.6, small * 2.2,
                                '+{}'.format(n), GOOD, small + 1) + 24
        # buttons
        by = cy - ph / 2 + 44
        cost = p.stage_cost(st['id'])
        can = p.can_start_stage(st['id'])
        buttons = [Button(g, 'Close', (cx - pw * 0.32, by), (150, 50),
                          self.close_panel, font_size=small + 2),
                   Button(g, 'Fight  ⚡{}'.format(cost),
                          (cx + pw * 0.32, by), (170, 54),
                          lambda: g.start_stage(st['id']), enabled=can,
                          font_size=small + 4, color=ACCENT if can else None)]
        if not can:
            wait = p.next_stamina_in()
            label('Not enough Stamina ({} / {}). +1 every {} min; tap the '
                  'Team bar to refill.'.format(
                      p.stamina(), cost,
                      load('team')['stamina']['regen_minutes']),
                  (cx, by + 46), g, small - 1, BAD)
        if best >= 3:
            left = p.sweeps_left()
            text = ('Sweep ⚡{} ({} free left)'.format(cost, left) if left
                    else 'Sweep ⚡{} ({})'.format(cost,
                                                 cost_text(p.sweep_cost())))
            buttons.append(Button(g, text, (cx, by), (pw * 0.34, 50),
                                  self.do_sweep, enabled=p.can_sweep(st['id']),
                                  font_size=small))
        else:
            label('Sweep opens at 3 stars', (cx, by), g, small - 1, DIM)
        self.buttons = buttons
