"""The Arena tab: pick a rival team to fight, and the Arena shop."""
from engine.arena import cfg as arena_cfg
from engine.data import load

from .game import Screen
from .sprites import stone_badge
from .hub import hero_picker, tab_bar, tip
from .widgets import (ACCENT, BTN, BTN_OFF, DIM, GOLD, GOOD, PANEL, TEXT,
                      Button, cost_text, frame, label, money, paragraph,
                      text_size, wallet_bar)

DIFF_COLORS = {'weaker': '#5fc46a', 'even': '#e8c547', 'stronger': '#e0544b'}


class ArenaScreen(Screen):
    def __init__(self, game):
        Screen.__init__(self, game)
        self.mode = 'rivals'      # rivals | shop
        self.picking = None       # gear offer id waiting for a hero
        self.note = ''

    def set_mode(self, mode):
        self.mode = mode
        self.note = ''
        self.game.rebuild()

    def refresh(self):
        self.game.profile.new_rivals()
        self.game.save()
        self.game.rebuild()

    def buy(self, offer):
        if offer.get('stone_hero'):
            self.finish(self.game.profile.arena_buy(offer['id']), offer)
        else:
            self.picking = offer['id']
        self.game.rebuild()

    def pick(self, hero_id):
        offer_id, self.picking = self.picking, None
        offer = next(o for o in self.game.profile.arena_offers()
                     if o['id'] == offer_id)
        self.finish(self.game.profile.arena_buy(offer_id, hero_id), offer)
        self.game.rebuild()

    def cancel(self):
        self.picking = None
        self.game.rebuild()

    def finish(self, got, offer):
        if not got:
            return
        self.game.save()
        items = [self.game.profile.items[i] for i in got['items']]
        self.note = ('Bought: ' + ', '.join(i['name'] for i in items[:7])
                     if items else 'Bought {}.'.format(offer['name']))

    def build(self):
        g = self.game
        p = g.profile
        w, h = g.size
        small = text_size(h)
        bar = tab_bar(self, 'Arena')
        label('Arena', (40, h - 44), g, small + 14, TEXT, bold=True,
              anchor=(0, 0.5))
        wallet_bar(g, p, w - 30, h - 44, small + 1)
        if not p.arena_open():
            from engine.team import cfg as team_cfg
            need = next(u['level'] for u in team_cfg()['unlocks']
                        if u['id'] == 'arena')
            label('The Arena opens at Team Level {} (you are {}).'.format(
                need, p.team_level),
                  (w / 2, h / 2 + 20), g, small + 6, TEXT, bold=True)
            label('Fight rival teams of heroes for Arena Points, then spend '
                  'them on gear and soul stones.', (w / 2, h / 2 - 20), g,
                  small, DIM)
            return
        tier = p.arena_tier()
        label('{}  ·  Rating {}  ·  🏅 {} Arena Points'.format(
            tier['name'], p.arena['rating'], money(p.wallet['arena'])),
            (40, h - 84), g, small + 2, tier['color'], bold=True,
            anchor=(0, 0.5))
        for i, (mode, text) in enumerate((('rivals', 'Fight'),
                                          ('shop', 'Arena Shop'))):
            self.buttons.append(Button(
                g, text, (w - 330 + i * 160, h - 90), (150, 40),
                lambda m=mode: self.set_mode(m), font_size=small + 1,
                color=ACCENT if mode == self.mode else BTN))
        if self.mode == 'shop':
            self.build_shop(small, bar)
        else:
            self.build_rivals(small, bar)

    def build_rivals(self, small, bar):
        g = self.game
        p = g.profile
        w, h = g.size
        left = p.arena_fights_left()
        cost = p.arena_fight_cost()
        label('Free fights today: {} / {}{}'.format(
            left, arena_cfg()['fights_per_day'],
            '' if left else '   ·   more fights {} each'.format(
                cost_text(cost))), (40, h - 120), g, small, DIM,
            anchor=(0, 0.5))
        self.buttons.append(Button(g, 'New rivals', (w - 110, h - 132),
                                   (160, 38), self.refresh,
                                   font_size=small - 1))
        rivals = p.arena_rivals()
        heroes = load('heroes')
        classes = load('classes')
        n = len(rivals)
        gap = 16
        x0, x1, y0, y1 = 30, w - 30, h - 160, bar + 20
        cw = (x1 - x0 - gap * (n - 1)) / n
        cy = (y0 + y1) / 2
        ch = y0 - y1
        power = p.party_power()
        for i, r in enumerate(rivals):
            d = p.difficulty(r)
            color = DIFF_COLORS[d['id']]
            cx = x0 + cw / 2 + i * (cw + gap)
            top = cy + ch / 2
            frame((cx, cy), (cw, ch), color, PANEL, g, width=3)
            label(d['name'], (cx, top - 26), g, small + 1, color, bold=True)
            label(r['name'], (cx, top - 58), g, small + 5, TEXT, bold=True)
            label('Power {}  (you {})'.format(money(r['power']), money(power)),
                  (cx, top - 88), g, small - 1, DIM)
            y = top - 124
            for hid in r['heroes']:
                hd = heroes[hid]
                label('{} {}  ·  {}'.format(hd['icon'], hd['name'].split()[0],
                                             classes[hd['class']]['name']),
                      (cx - cw / 2 + 20, y), g, small, TEXT, anchor=(0, 0.5))
                y -= small + 12
            label('Lv {}'.format(r['level']), (cx, y - 4), g, small - 1, DIM)
            label('Win: 🏅 {}  ·  rating +{}'.format(d['win_points'],
                                                    d['win_rating']),
                  (cx, cy - ch / 2 + 96), g, small, GOLD)
            label('Loss: 🏅 {}  ·  rating {}'.format(
                arena_cfg()['loss_points'], arena_cfg()['loss_rating']),
                (cx, cy - ch / 2 + 70), g, small - 2, DIM)
            ok = p.can_fight_arena()
            text = 'Fight' if left else 'Fight ({})'.format(cost_text(cost))
            self.buttons.append(Button(
                g, text, (cx, cy - ch / 2 + 32), (cw * 0.7, 46),
                lambda i=i: g.start_arena(i), enabled=ok,
                font_size=small + 2, color=ACCENT if ok else None))
        tip(self, 'arena', 'The Arena',
            'Fight rival teams of heroes. Pick a weaker team for an easy win '
            'or a stronger one for more points and rating. You have {} free '
            'fights a day. Arena Points buy gear and 5-stone packs for your '
            'Rare and better heroes.'.format(arena_cfg()['fights_per_day']))

    def build_shop(self, small, bar):
        g = self.game
        p = g.profile
        w, h = g.size
        label('Gear is made at your strongest hero\'s level. Stone packs: '
              'once a day each.', (40, h - 120), g, small, DIM,
              anchor=(0, 0.5))
        offers = p.arena_offers()
        cols = 3
        rows = max(1, (len(offers) + cols - 1) // cols)
        gap = 14
        x0, x1, y0, y1 = 30, w - 30, h - 144, bar + 50
        cw = (x1 - x0 - gap * (cols - 1)) / cols
        ch = min(150, (y0 - y1 - gap * (rows - 1)) / rows)
        for i, o in enumerate(offers):
            r, c = i // cols, i % cols
            cx = x0 + cw / 2 + c * (cw + gap)
            cy = y0 - ch / 2 - r * (ch + gap)
            state = p.arena_offer_state(o)
            frame((cx, cy), (cw, ch), GOLD if state == 'ok' else BTN_OFF,
                  PANEL, g, width=2)
            label(o['name'], (cx, cy + ch * 0.28), g, small + 2, TEXT,
                  bold=True)
            if o.get('stone_hero'):
                stone_badge(g, o['stone_hero'],
                            (cx - cw / 2 + ch * 0.28, cy + ch * 0.02),
                            ch * 0.40)
            if o.get('stone_hero'):
                hid = o['stone_hero']
                nxt = p.ascend_cost(hid)
                what = 'Has {}{}'.format(p.stones_of(hid), ' / {}'.format(
                    nxt['stones']) if nxt else '')
            elif o.get('set'):
                what = 'All 7 slots, weapon for a hero you pick'
            else:
                what = 'A random slot, for a hero you pick'
            label(what, (cx, cy + ch * 0.10), g, small - 2, DIM)
            label(cost_text(o['cost']), (cx, cy - ch * 0.07), g, small + 1,
                  GOLD)
            self.buttons.append(Button(
                g, 'Sold out today' if state == 'sold' else 'Buy',
                (cx, cy - ch * 0.34), (cw * 0.55, 36),
                lambda o=o: self.buy(o), enabled=state == 'ok',
                font_size=small, color=ACCENT if state == 'ok' else None))
        if self.note:
            label(self.note[:90], (w / 2, bar + 26), g, small, GOOD)
        if self.picking:
            hero_picker(self, 'Who is this gear for?',
                        'The weapon will be one they can use. It goes in '
                        'your bag.', self.pick, self.cancel)
