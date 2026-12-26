"""Bag tab: every item, sorted and filtered, with lock and scrap."""
from engine import gear as G
from engine.data import load
from engine.units import short_name

from .game import Screen
from .hub import tab_bar, tip
from .widgets import (ACCENT, BTN, BTN_OFF, DIM, GOOD, TEXT, Button, frame,
                      label, money, text_size, wallet_bar)

PAGE = 6                         # items per page
SORTS = ('Rarity', 'Level', 'Slot')
BULK = ('common', 'uncommon')


class BagScreen(Screen):
    def __init__(self, game):
        Screen.__init__(self, game)
        self.slot = None         # None = every slot
        self.sort = 'Rarity'
        self.page = 0
        self.confirm = None
        self.note = ''

    def set(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        if 'page' not in kw:
            self.page = 0
        self.confirm = None
        self.game.rebuild()

    def scrap(self, key, action):
        if self.confirm != key:
            self.confirm = key
        else:
            self.note = action()
            self.confirm = None
            self.game.save()
        self.game.rebuild()

    def items(self):
        p = self.game.profile
        order = list(load('rarities'))
        items = [it for it in p.items.values()
                 if self.slot is None or it['slot'] == self.slot]
        if self.sort == 'Rarity':
            key = lambda it: (-order.index(it['rarity']), -it['level'])
        elif self.sort == 'Level':
            key = lambda it: (-it['level'], -order.index(it['rarity']))
        else:
            key = lambda it: (G.slot_order().index(it['slot']),
                              -order.index(it['rarity']))
        return sorted(items, key=key)

    def build(self):
        g = self.game
        p = g.profile
        w, h = g.size
        small = text_size(h)
        bar = tab_bar(self, 'Bag')
        label('Bag', (40, h - 44), g, small + 14, TEXT, bold=True,
              anchor=(0, 0.5))
        label('{} / {} items'.format(len(p.items), p.bag_limit()),
              (130, h - 44), g, small + 1, DIM, anchor=(0, 0.5))
        wallet_bar(g, p, w - 30, h - 44, small + 1)

        # filters: slot, then sort
        names = [('All', None)] + [(load('gear')['slots'][s]['name'], s)
                                   for s in G.slot_order()]
        fx, fy = 30, h - 92
        fw = (w * 0.66 - fx) / len(names) - 6
        for text, slot in names:
            self.buttons.append(Button(
                g, text, (fx + fw / 2, fy), (fw, 38),
                lambda s=slot: self.set(slot=s), font_size=small - 1,
                color=ACCENT if slot == self.slot else BTN))
            fx += fw + 6
        label('Sort:', (w * 0.68, fy), g, small - 1, DIM, anchor=(0, 0.5))
        sx = w * 0.68 + small * 3
        sw = (w - 30 - sx) / len(SORTS) - 6
        for s in SORTS:
            self.buttons.append(Button(
                g, s, (sx + sw / 2, fy), (sw, 38),
                lambda s=s: self.set(sort=s), font_size=small - 1,
                color=ACCENT if s == self.sort else BTN))
            sx += sw + 6

        # bulk scrap along the bottom
        by = bar + 34
        label('Scrap unused:', (30, by), g, small - 1, DIM, anchor=(0, 0.5))
        bx = 30 + small * 7.5
        for rarity in BULK:
            unused = p.unused(rarity)
            gold = sum(G.scrap_value(it) for it in unused)
            key = 'bulk:' + rarity
            sure = self.confirm == key
            text = ('Sure? {} for +{}'.format(len(unused), money(gold)) if sure
                    else '{} ({})'.format(load('rarities')[rarity]['name'],
                                          len(unused)))

            def bulk(r=rarity):
                n, gold = p.scrap_unused(r)
                return 'Scrapped {} items for {} gold.'.format(n, gold)
            self.buttons.append(Button(
                g, text, (bx + 95, by), (184, 40),
                lambda k=key, a=bulk: self.scrap(k, a), enabled=bool(unused),
                font_size=small - 1, color='#6a2f2f' if sure else None))
            bx += 196
        label('Locked items are never scrapped.', (w - 30, by), g,
              small - 2, DIM, anchor=(1, 0.5))
        if self.note:
            label(self.note, (w - 30, by + 30), g, small - 1, GOOD,
                  anchor=(1, 0.5))

        # the list
        items = self.items()
        pages = max(1, (len(items) + PAGE - 1) // PAGE)
        self.page = max(0, min(self.page, pages - 1))
        shown = items[self.page * PAGE:(self.page + 1) * PAGE]
        y0, y1 = fy - 30, by + 70
        row_h = min(86, (y0 - y1) / PAGE)
        rar = load('rarities')
        for i, it in enumerate(shown):
            cy = y0 - row_h * (i + 0.5)
            color = rar[it['rarity']]['color']
            frame((w / 2, cy), (w - 60, row_h - 8), color, BTN_OFF, g,
                  width=2)
            x = 46
            label(('🔒 ' if it.get('locked') else '') + G.display_name(it),
                  (x, cy + row_h * 0.18), g, small + 1, color, bold=True,
                  anchor=(0, 0.5))
            wearer = p.wearer(it['id'])
            sname = load('gear')['slots'][it['slot']]['name']
            if it['slot'] == 'weapon':
                sname = load('gear')['weapon_kinds'][it['kind']]['name']
            info = '{} · {} · Lv {}{}'.format(
                rar[it['rarity']]['name'], sname, it['level'],
                ' · worn by ' + short_name(wearer) if wearer else '')
            label(info, (x, cy - row_h * 0.16), g, small - 2, DIM,
                  anchor=(0, 0.5))
            label('   '.join(G.format_stat(s, v)
                             for s, v in G.item_stats(it).items()),
                  (w * 0.42, cy), g, small - 1, TEXT, anchor=(0, 0.5))
            self.buttons.append(Button(
                g, 'Unlock' if it.get('locked') else 'Lock',
                (w - 190, cy), (100, 40),
                lambda iid=it['id']: (p.toggle_lock(iid), g.save(),
                                      g.rebuild()),
                font_size=small - 1))
            key = it['id']
            sure = self.confirm == key
            self.buttons.append(Button(
                g, '+{}?'.format(money(G.scrap_value(it))) if sure else 'Scrap',
                (w - 82, cy), (96, 40),
                lambda k=key: self.scrap(k, lambda k=k: 'Scrapped for {} gold.'
                                         .format(p.discard(k))),
                enabled=not it.get('locked'), font_size=small - 1,
                color='#6a2f2f' if sure else None))
        if not items:
            label('Nothing here yet. Win stages to find gear.', (w / 2, h / 2),
                  g, small + 1, DIM)
        if pages > 1:
            py = y1 - 22
            self.buttons.append(Button(g, '<', (w / 2 - 110, py), (60, 36),
                                       lambda: self.set(page=self.page - 1),
                                       enabled=self.page > 0))
            label('Page {} / {}'.format(self.page + 1, pages), (w / 2, py), g,
                  small - 1, DIM)
            self.buttons.append(Button(g, '>', (w / 2 + 110, py), (60, 36),
                                       lambda: self.set(page=self.page + 1),
                                       enabled=self.page < pages - 1))
        tip(self, 'bag', 'Your bag',
            'All your gear in one place. Filter by slot, sort, lock what you '
            'want to keep, and scrap the rest for gold. Equip items from a '
            "hero's Gear screen.")
