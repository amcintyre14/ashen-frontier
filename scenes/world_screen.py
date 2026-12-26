"""The world map: stages with stars on the left, your party on the right."""
from engine.campaign import PARTY_SIZE, all_stages, exp_to_next, world_of
from engine.data import load
from engine.units import ROLE_NAMES, hero_role

from .game import Screen
from .widgets import (dot, text_size, ACCENT, BTN, BTN_OFF, DIM, GOLD, PANEL, TEXT, Bar,
                      Button, frame, label, rect, stars_text, wallet_bar)


class WorldScreen(Screen):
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
        gtop, gbot = h - 110, 40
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
                         lambda sid=st['id']: g.start_stage(sid),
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
            label('Recommended Lv {}'.format(st['level']) if unlocked
                  else 'Locked', (cx, cy - bh * 0.36), g, small - 1, DIM)

        # ---- wallet and star rewards, top right
        px0, px1 = w * 0.67, w - 24
        wallet_bar(g, p, px1, h - 30, small + 1)
        ready = p.claimable()
        self.buttons.append(Button(
            g, '★ Star Rewards' + (' ({})'.format(ready) if ready else ''),
            ((px0 + px1) / 2, h - 72), (px1 - px0, 40), g.show_rewards,
            font_size=small + 1, color=ACCENT if ready else None))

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
        label('Tap a hero for their card and gear', ((px0 + px1) / 2, ptop - 18),
              g, small - 1, DIM)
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
            cap = p.level_cap()
            lvl = state['level']
            if lvl >= cap:          # no EXP bar to fill: say so instead
                label('Lv {}  ·  Max level'.format(lvl), (lx + 60, cy - 20),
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
