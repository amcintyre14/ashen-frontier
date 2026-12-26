"""A hero's gear: seven slots on the left, items for the chosen slot on
the right. Tap Equip to wear an item; Scrap twice to throw it away."""
from engine import gear as G
from engine.data import load
from engine.units import short_name

from .game import Screen
from .widgets import (dot, text_size, ACCENT, BTN, BTN_OFF, DIM, GOOD, PANEL, PANEL_HI, TEXT,
                      Button, frame, label, money, wallet_bar)

PAGE_SIZE = 5            # items listed per page on the right
BULK_SCRAP = ('common', 'uncommon')   # rarities offered for bulk scrap


def rarity_color(item):
    return load('rarities')[item['rarity']]['color']


def stat_line(item, attack_stat):
    return '   '.join(G.format_stat(s, v, attack_stat)
                      for s, v in G.item_stats(item).items())


class GearScreen(Screen):
    def __init__(self, game, hero_id, slot='weapon'):
        Screen.__init__(self, game)
        self.hero_id = hero_id
        self.slot = slot
        self.page = 0
        self.confirm = None      # item id waiting for a second Scrap tap
        self.note = ''           # what the last scrap paid

    # ------------------------------------------------------------ actions
    def pick_slot(self, slot):
        self.slot, self.page, self.confirm = slot, 0, None
        self.game.rebuild()

    def switch(self, hero_id):
        """Show another hero's gear, keeping the chosen slot."""
        self.hero_id, self.page, self.confirm = hero_id, 0, None
        self.game.rebuild()

    def roster(self):
        p = self.game.profile
        return list(p.party) + [h for h in load('heroes')
                                if h in p.heroes and h not in p.party]

    def turn_page(self, step):
        self.page += step
        self.confirm = None
        self.game.rebuild()

    def equip(self, item_id):
        self.game.profile.equip(self.hero_id, item_id)
        self.done()

    def unequip(self):
        self.game.profile.unequip(self.hero_id, self.slot)
        self.done()

    def enhance(self, item_id):
        self.game.profile.enhance(item_id)
        self.done()

    def unequip_all(self):
        self.game.profile.unequip_all(self.hero_id)
        self.done()

    def auto(self):
        self.game.profile.auto_equip(self.hero_id)
        self.done()

    def scrap(self, item_id):
        if self.confirm != item_id:
            self.confirm = item_id
        else:
            gold = self.game.profile.discard(item_id)
            self.note = 'Scrapped for {} gold.'.format(gold)
            self.confirm = None
        self.done()

    def scrap_bulk(self, rarity):
        key = 'bulk:' + rarity
        if self.confirm != key:
            self.confirm = key
            self.game.rebuild()
            return
        n, gold = self.game.profile.scrap_unused(rarity)
        self.note = 'Scrapped {} {} item{} for {} gold.'.format(
            n, load('rarities')[rarity]['name'], '' if n == 1 else 's', gold)
        self.confirm = None
        self.game.save()
        self.game.rebuild()

    def done(self):
        self.confirm = self.confirm if self.confirm in \
            self.game.profile.items else None
        self.page = self.page
        self.game.save()
        self.game.rebuild()

    # ------------------------------------------------------------ layout
    def build(self):
        g = self.game
        p = g.profile
        w, h = g.size
        small = text_size(h)
        hid = self.hero_id
        hero = load('heroes')[hid]
        cls = load('classes')[hero['class']]
        atk_stat = cls['attack_stat']
        rarity = load('rarities')[hero['rarity']]

        frame((w / 2, h / 2), (w - 32, h - 32), rarity['color'], PANEL, g,
              width=5)
        self.buttons.append(Button(g, 'Back', (90, h - 50), (120, 44),
                                   lambda: g.show_hero(hid),
                                   font_size=small + 3))
        label("{}'s Gear".format(hero['name']), (w / 2, h - 50), g,
              small + 12, TEXT, bold=True)
        wallet_bar(g, p, w - 50, h - 44, small)
        label('Bag {} / {}'.format(len(p.items), load('gear')['bag_limit']),
              (w - 50, h - 70), g, small - 1, DIM, anchor=(1, 0.5))

        # ---- left: the seven slots
        lx0, lx1 = 40, w * 0.42
        # ---- hero tabs: tap a name, or the arrows, to switch heroes
        roster = self.roster()
        i = roster.index(hid)
        tx0, tx1, ty = 40, w - 40, h - 108
        arrow = 56
        self.buttons.append(Button(
            g, '<', (tx0 + arrow / 2, ty), (arrow, 44),
            lambda prev=roster[(i - 1) % len(roster)]: self.switch(prev),
            font_size=small + 6))
        self.buttons.append(Button(
            g, '>', (tx1 - arrow / 2, ty), (arrow, 44),
            lambda nxt=roster[(i + 1) % len(roster)]: self.switch(nxt),
            font_size=small + 6))
        gap = 8
        bx0, bx1 = tx0 + arrow + gap, tx1 - arrow - gap
        tw = (bx1 - bx0 - gap * (len(roster) - 1)) / len(roster)
        for n, other in enumerate(roster):
            cx = bx0 + tw / 2 + n * (tw + gap)
            worn = len(p.gear_of(other))
            text = '{} {}/7'.format(load('heroes')[other]['name'].split()[0],
                                    worn)
            self.buttons.append(Button(
                g, text, (cx, ty), (tw, 44),
                lambda other=other: self.switch(other),
                font_size=small - (1 if len(roster) > 6 else 0),
                color=ACCENT if other == hid else
                (BTN if other in p.party else BTN_OFF)))
            if p.better_gear(other):
                dot(g, (cx + tw / 2 - 6, ty + 18), small)

        top = h - 146
        row_h = min(64, (top - 190) / 7)
        better = p.better_gear(hid)
        for i, slot in enumerate(G.slot_order()):
            cy = top - row_h * (i + 0.5)
            cx = (lx0 + lx1) / 2
            item = p.equipped(hid, slot)
            chosen = slot == self.slot
            btn = Button(g, '', (cx, cy), (lx1 - lx0, row_h - 6),
                         lambda s=slot: self.pick_slot(s),
                         color=PANEL_HI if chosen else BTN)
            self.buttons.append(btn)
            if chosen:
                frame((cx, cy), (lx1 - lx0, row_h - 6), ACCENT, PANEL_HI, g,
                      width=2)
            if slot in better:
                dot(g, (lx1 - 12, cy + row_h * 0.22), small)
            sname = load('gear')['slots'][slot]['name']
            if slot == 'weapon':
                sname = load('gear')['weapon_kinds'][cls['weapon']]['name']
            label(sname, (lx0 + 14, cy + row_h * 0.18), g, small - 2, DIM,
                  anchor=(0, 0.5))
            if item:
                label(G.display_name(item), (lx0 + 14, cy - row_h * 0.14), g,
                      small + 1, rarity_color(item), bold=True,
                      anchor=(0, 0.5))
                label(G.format_stat(item['main'][0], item['main'][1],
                                    atk_stat),
                      (lx1 - 14, cy - row_h * 0.14), g, small - 1, TEXT,
                      anchor=(1, 0.5))
            else:
                label('Empty', (lx0 + 14, cy - row_h * 0.14), g, small,
                      DIM, anchor=(0, 0.5))

        by = top - row_h * 7 - 34
        bw = (lx1 - lx0 - 16) / 3
        self.buttons.append(Button(g, 'Auto-equip', (lx0 + bw / 2, by),
                                   (bw, 44), self.auto, font_size=small))
        has = p.equipped(hid, self.slot) is not None
        self.buttons.append(Button(g, 'Unequip', ((lx0 + lx1) / 2, by),
                                   (bw, 44), self.unequip, enabled=has,
                                   font_size=small))
        self.buttons.append(Button(g, 'Unequip all', (lx1 - bw / 2, by),
                                   (bw, 44), self.unequip_all,
                                   enabled=bool(p.gear_of(hid)),
                                   font_size=small))
        totals = G.gear_totals(p.gear_of(hid))
        text = '   '.join(G.format_stat(s, round(v, 3) if
                                       load('gear')['stats'][s]['pct'] else v,
                                       atk_stat)
                          for s, v in sorted(totals.items(), key=lambda kv:
                                             list(load('gear')['stats'])
                                             .index(kv[0])))
        label('Gear adds:', (lx0, by - 44), g, small - 1, DIM,
              anchor=(0, 0.5))
        self.wrapped(text or 'nothing yet', lx0, by - 66, lx1 - lx0,
                     small - 2, GOOD if text else DIM)

        # ---- right: items for the chosen slot
        rx0, rx1 = w * 0.45, w - 40

        # bulk scrap of unworn low-rarity items, along the bottom right
        bx = rx0
        label('Scrap unused:', (bx, 56), g, small - 1, DIM, anchor=(0, 0.5))
        bx += small * 7.5
        for rarity in BULK_SCRAP:
            items = p.unused(rarity)
            gold = sum(G.scrap_value(it) for it in items)
            sure = self.confirm == 'bulk:' + rarity
            name = load('rarities')[rarity]['name']
            text = ('Sure? {} for +{}'.format(len(items), money(gold)) if sure
                    else '{} ({})'.format(name, len(items)))
            self.buttons.append(Button(
                g, text, (bx + 95, 56), (184, 40),
                lambda r=rarity: self.scrap_bulk(r), enabled=bool(items),
                font_size=small - 1, color='#6a2f2f' if sure else None))
            bx += 196
        if self.note:
            label(self.note, (rx1, 92), g, small - 1, GOOD, anchor=(1, 0.5))

        items = p.items_for(hid, self.slot)
        current = p.equipped(hid, self.slot)
        items = [it for it in items if it is not current]
        sname = load('gear')['slots'][self.slot]['name']
        if self.slot == 'weapon':
            sname = load('gear')['weapon_kinds'][cls['weapon']]['name']
        card_h = min(104, (top - 220) / (PAGE_SIZE + 1))   # room for bulk scrap
        y0 = top - 10
        if current:
            self.item_card(current, (rx0, rx1), y0 - card_h / 2, card_h,
                           atk_stat, small, 'Equipped')
            gold = G.enhance_cost(current)
            if gold is None:
                label('Max +{}'.format(current['enh']),
                      (rx1 - 70, y0 - card_h / 2), g, small, GOOD, bold=True)
            else:
                ok = p.can_afford({'gold': gold})
                self.buttons.append(Button(
                    g, 'Enhance  🪙 {}'.format(money(gold)),
                    (rx1 - 95, y0 - card_h / 2), (170, 40),
                    lambda iid=current['id']: self.enhance(iid), enabled=ok,
                    font_size=small - 1, color=ACCENT if ok else None))
            y0 -= card_h + 14
        label('{} items in your bag'.format(sname), (rx0, y0), g,
              small + 4, TEXT, bold=True, anchor=(0, 0.5))
        y0 -= 22
        if not items:
            msg = ('No {} for {} yet. Clear stages to find gear.'.format(
                load('gear')['weapon_kinds'][cls['weapon']]['name'].lower()
                + 's' if self.slot == 'weapon' else 'items for this slot',
                short_name(hid)))
            label(msg, (rx0, y0 - 20), g, small, DIM, anchor=(0, 0.5))
            return
        pages = (len(items) + PAGE_SIZE - 1) // PAGE_SIZE
        self.page = max(0, min(self.page, pages - 1))
        shown = items[self.page * PAGE_SIZE:(self.page + 1) * PAGE_SIZE]
        for i, it in enumerate(shown):
            cy = y0 - card_h * (i + 0.5)
            wearer = p.wearer(it['id'])
            self.item_card(it, (rx0, rx1), cy, card_h, atk_stat, small,
                           'worn by ' + short_name(wearer) if wearer else '')
            if current:
                diff = G.score(it, cls['role']) - G.score(current,
                                                          cls['role'])
                tag, col = (('better', GOOD) if diff > 0.05 else
                            ('worse', DIM) if diff < -0.05 else
                            ('similar', DIM))
                label(tag, (rx1 - 220, cy + card_h * 0.22), g, small - 1,
                      col, bold=True, anchor=(1, 0.5))
            self.buttons.append(Button(
                g, 'Equip', (rx1 - 150, cy), (100, 40),
                lambda iid=it['id']: self.equip(iid), font_size=small))
            sure = self.confirm == it['id']
            self.buttons.append(Button(
                g, '+{}?'.format(money(G.scrap_value(it))) if sure else 'Scrap',
                (rx1 - 50, cy), (84, 40),
                lambda iid=it['id']: self.scrap(iid), font_size=small,
                color='#6a2f2f' if sure else None))
        if pages > 1:
            py = y0 - card_h * PAGE_SIZE - 26
            self.buttons.append(Button(g, '<', (rx0 + 30, py), (60, 40),
                                       lambda: self.turn_page(-1),
                                       enabled=self.page > 0))
            label('Page {} / {}'.format(self.page + 1, pages),
                  ((rx0 + rx1) / 2, py), g, small, DIM)
            self.buttons.append(Button(g, '>', (rx1 - 30, py), (60, 40),
                                       lambda: self.turn_page(1),
                                       enabled=self.page < pages - 1))

    def item_card(self, it, xs, cy, card_h, atk_stat, small, note):
        g = self.game
        rx0, rx1 = xs
        frame(((rx0 + rx1) / 2, cy), (rx1 - rx0, card_h - 8),
              rarity_color(it), BTN_OFF, g, width=2)
        x = rx0 + 14
        label(G.display_name(it), (x, cy + card_h * 0.22), g, small + 2,
              rarity_color(it), bold=True, anchor=(0, 0.5))
        info = '{} · Lv {}'.format(load('rarities')[it['rarity']]['name'],
                                   it['level'])
        if note:
            info += ' · ' + note
        label(info, (x, cy), g, small - 2, DIM, anchor=(0, 0.5))
        label(stat_line(it, atk_stat), (x, cy - card_h * 0.22), g,
              small - 1, TEXT, anchor=(0, 0.5))

    def wrapped(self, text, x, y, width, size, color):
        from .widgets import paragraph
        return paragraph(text, x, y, width, self.game, size, color)
