"""Shop tab: a daily rotation of offers for gold or gems."""
from engine.data import load

from .game import Screen
from .sprites import stone_badge
from .hub import hero_picker, tab_bar, tip
from .widgets import (ACCENT, BTN_OFF, DIM, GOLD, GOOD, PANEL, TEXT, Button,
                      cost_text, frame, label, text_size, wallet_bar)

COLS = 3


class ShopScreen(Screen):
    def __init__(self, game):
        Screen.__init__(self, game)
        self.picking = None       # offer id waiting for a hero
        self.note = ''

    def buy(self, offer):
        p = self.game.profile
        self.hero = offer.get('stone_hero')
        if self.hero:
            self.finish(p.buy(offer['id']), offer)
        elif p.needs_hero(offer) or p.needs_hero(offer.get('give', {})):
            self.picking = offer['id']
        else:
            self.finish(self.game.profile.buy(offer['id']), offer)
        self.game.rebuild()

    def pick(self, hero_id):
        self.hero = hero_id
        offer = next(o for o in self.game.profile.shop_offers()
                     if o['id'] == self.picking)
        self.finish(self.game.profile.buy(self.picking, hero_id), offer)
        self.picking = None
        self.game.rebuild()

    def cancel(self):
        self.picking = None
        self.game.rebuild()

    def finish(self, got, offer):
        if not got:
            return
        self.game.save()
        items = [self.game.profile.items[i] for i in got['items']]
        if items:
            self.note = 'Bought: ' + ', '.join(i['name'] for i in items[:7])
        else:
            self.note = 'Bought {}.'.format(offer['name'])

    def build(self):
        g = self.game
        p = g.profile
        w, h = g.size
        small = text_size(h)
        bar = tab_bar(self, 'Shop')
        label('Shop', (40, h - 44), g, small + 14, TEXT, bold=True,
              anchor=(0, 0.5))
        label('New offers every day. Each daily offer can be bought once.',
              (40, h - 82), g, small, DIM, anchor=(0, 0.5))
        wallet_bar(g, p, w - 30, h - 44, small + 1)
        offers = p.shop_offers()
        rows = (len(offers) + COLS - 1) // COLS
        x0, x1, y0, y1 = 30, w - 30, h - 112, bar + 60
        gap = 16
        cw = (x1 - x0 - gap * (COLS - 1)) / COLS
        ch = min(190, (y0 - y1 - gap * (rows - 1)) / rows)
        for i, offer in enumerate(offers):
            r, c = i // COLS, i % COLS
            cx = x0 + cw / 2 + c * (cw + gap)
            cy = y0 - ch / 2 - r * (ch + gap)
            state = p.offer_state(offer)
            frame((cx, cy), (cw, ch), GOLD if state == 'ok' else BTN_OFF,
                  PANEL, g, width=2)
            label(offer['name'], (cx, cy + ch * 0.26), g, small + 4, TEXT,
                  bold=True)
            if offer.get('stone_hero'):
                stone_badge(g, offer['stone_hero'],
                            (cx - cw / 2 + ch * 0.26, cy + ch * 0.06),
                            ch * 0.36)
            what = ''
            if offer.get('set'):
                what = 'All 7 slots, weapon for a hero you pick'
            elif offer.get('item'):
                what = 'A random slot, for a hero you pick'
            elif offer.get('stone_hero'):
                hid = offer['stone_hero']
                cost = p.ascend_cost(hid)
                what = 'Has {}{}'.format(p.stones_of(hid),
                                         ' / {} for the next star'.format(
                                             cost['stones']) if cost else '')
            elif offer.get('bag'):
                what = 'Bag: {} / {} items'.format(len(p.items),
                                                   p.bag_limit())
            label(what, (cx, cy + ch * 0.06), g, small - 2, DIM)
            label(cost_text(offer['cost']), (cx, cy - ch * 0.12), g,
                  small + 2, GOLD)
            text = {'ok': 'Buy', 'sold': 'Sold out today', 'max': 'Maxed',
                    'poor': 'Buy'}[state]
            self.buttons.append(Button(
                g, text, (cx, cy - ch * 0.32), (cw * 0.6, 44),
                lambda o=offer: self.buy(o), enabled=state == 'ok',
                font_size=small + 1, color=ACCENT if state == 'ok' else None))
        if self.note:
            label(self.note[:90], (w / 2, bar + 30), g, small, GOOD)
        if self.picking:
            hero_picker(self, 'Who is this gear for?',
                        'The weapon will be one they can use. It goes '
                        'in your bag.', self.pick, self.cancel)
        tip(self, 'shop', 'The shop',
            'Spend gold and gems on tomes, soul stones, gear and bag '
            'space. The offers change every day.')
