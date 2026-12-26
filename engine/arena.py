"""The Arena: fights against rival teams of heroes, mixed into the Profile.

Rivals are AI teams built from the game's heroes, as many as your party,
at your party's average level, with their core stats scaled so the team's
power is a set share of yours (data/arena.json). They fight with the same
choices Auto makes for your heroes. Wins pay Arena Points and rating;
Arena Points buy gear and soul stone packs in the Arena shop.
"""
import random

from .data import load
from .units import CORE, make_hero, short_name


def cfg():
    return load('arena')


def team_power(units):
    from .hub import stat_power
    return sum(stat_power(dict(u.base)) for u in units)


class ArenaMixin:
    def init_arena(self):
        self.arena = {'rating': cfg()['start_rating'],
                      'best': cfg()['start_rating'], 'wins': 0, 'losses': 0,
                      'rivals': [], 'packs': {'date': None, 'bought': []}}

    # ------------------------------------------------------------ state
    def arena_open(self):
        return self.mode_open('arena')       # Team Level 10

    def arena_tier(self, rating=None):
        rating = self.arena['rating'] if rating is None else rating
        return [t for t in cfg()['tiers'] if rating >= t['min']][-1]

    def arena_fights_left(self):
        self.new_day()
        return max(0, cfg()['fights_per_day'] - self.daily.get('arena', 0))

    def arena_fight_cost(self):
        return {} if self.arena_fights_left() else \
            {'gems': cfg()['extra_fight_gems']}

    # ------------------------------------------------------------ rivals
    def arena_rivals(self, rng=None):
        """Three rival teams, one per difficulty (made when needed)."""
        if not self.arena['rivals']:
            self.new_rivals(rng)
        return self.arena['rivals']

    def new_rivals(self, rng=None):
        rng = rng or random.Random()
        c = cfg()
        size = len(self.party)
        level = int(round(sum(self.heroes[h]['level'] for h in self.party)
                          / float(size)))
        power = self.party_power()
        names = rng.sample(c['team_names'], len(c['difficulty']))
        self.arena['rivals'] = [
            {'name': name, 'difficulty': d['id'], 'level': level,
             'heroes': rng.sample(sorted(load('heroes')), size),
             'power': int(round(power * d['power'])),
             'seed': rng.randrange(1 << 30)}
            for name, d in zip(names, c['difficulty'])]
        return self.arena['rivals']

    def difficulty(self, rival):
        return next(d for d in cfg()['difficulty']
                    if d['id'] == rival['difficulty'])

    def rival_units(self, rival):
        """Battle units for a rival team, scaled to the rival's power."""
        units = []
        for i, hid in enumerate(rival['heroes']):
            u = make_hero(hid, rival['level'], uid='r{}'.format(i))
            u.is_hero = False
            u.smart = True                 # chooses like Auto does
            u.name = 'Rival ' + short_name(hid)
            units.append(u)
        k = rival['power'] / float(max(1, team_power(units)))
        for u in units:
            for s in CORE:
                u.base[s] = max(1, int(round(u.base[s] * k)))
            u.max_hp = u.hp = u.base['hp']
        return units

    def can_fight_arena(self):
        return self.arena_open() and self.can_afford(self.arena_fight_cost())

    def start_arena(self, index, seed=None):
        """Pay for the fight (free ones first) and return the Battle."""
        from .combat import Battle
        if not self.can_fight_arena():
            return None
        rival = self.arena_rivals()[index]
        self.pay(self.arena_fight_cost())
        self.daily['arena'] = self.daily.get('arena', 0) + 1
        heroes = [make_hero(hid, self.heroes[hid]['level'],
                            gear=self.gear_of(hid), rank=self.rank(hid),
                            ability_levels=self.heroes[hid].get(
                                'ability_levels'))
                  for hid in self.party]
        stage = {'id': 'arena', 'name': 'Arena: ' + rival['name'],
                 'level': rival['level'], 'waves': [[]],
                 'team': self.rival_units(rival)}
        battle = Battle(heroes, stage, seed=seed if seed is not None
                        else rival['seed'])
        battle.arena_rival = index
        return battle

    def finish_arena(self, battle, rng=None):
        """Points and rating for a finished arena fight, then new rivals."""
        c = cfg()
        rival = self.arena['rivals'][battle.arena_rival]
        d = self.difficulty(rival)
        won = battle.result == 'victory'
        points = d['win_points'] if won else c['loss_points']
        change = d['win_rating'] if won else c['loss_rating']
        before = self.arena_tier()
        a = self.arena
        a['rating'] = max(0, a['rating'] + change)
        a['best'] = max(a['best'], a['rating'])
        a['wins' if won else 'losses'] += 1
        self.give({'arena': points})
        if won:
            self.count('arena_wins')
        self.new_rivals(rng)
        tier = self.arena_tier()
        return {'result': battle.result, 'arena': True, 'rival': rival,
                'points': points, 'rating_change': change,
                'rating': a['rating'], 'tier': tier['name'],
                'promoted': tier['min'] > before['min']}

    # ------------------------------------------------------------ shop
    def arena_offers(self):
        """The Arena shop: gear, then a stone pack for each hero of
        min_rarity or higher that you own."""
        c = cfg()
        order = list(load('rarities'))
        packs = c['stone_packs']
        heroes = load('heroes')
        out = [dict(o) for o in c['shop']]
        for hid in sorted(self.heroes,
                          key=lambda h: (-order.index(heroes[h]['rarity']), h)):
            rarity = heroes[hid]['rarity']
            if order.index(rarity) < order.index(packs['min_rarity']):
                continue
            out.append({'id': 'pack_' + hid, 'stone_hero': hid,
                        'name': '{} {} soul stones'.format(
                            packs['stones'], heroes[hid]['name'].split()[0]),
                        'give': {'stones': packs['stones']},
                        'cost': dict(packs['prices'][rarity])})
        return out

    def arena_offer_state(self, offer):
        """'ok', 'sold' (a stone pack bought today) or 'poor'."""
        if offer.get('stone_hero'):
            log = self.arena['packs']
            if log.get('date') == self.today() and offer['id'] in log['bought']:
                return 'sold'
        return 'ok' if self.can_afford(offer['cost']) else 'poor'

    def arena_buy(self, offer_id, hero_id=None, rng=None):
        """Buy from the Arena shop. Gear needs hero_id (the weapon's kind).
        Returns {'wallet': {...}, 'items': [ids]} or None."""
        from . import gear as G
        offer = next((o for o in self.arena_offers() if o['id'] == offer_id),
                     None)
        if not offer or self.arena_offer_state(offer) != 'ok':
            return None
        hero_id = offer.get('stone_hero', hero_id)
        if hero_id not in self.heroes:
            return None
        self.pay(offer['cost'])
        out = {'wallet': {}, 'items': []}
        rng = rng or random.Random()
        if offer.get('give'):
            self.give(offer['give'], out['wallet'], hero_id)
            log = self.arena['packs']
            if log.get('date') != self.today():
                self.arena['packs'] = log = {'date': self.today(),
                                             'bought': []}
            log['bought'].append(offer['id'])
        level = max(h['level'] for h in self.heroes.values())
        slots = G.slot_order() if offer.get('set') else \
            ([rng.choice(G.slot_order())] if offer.get('item') else [])
        for slot in slots:
            out['items'].append(self.new_item(
                slot, offer.get('set') or offer['item'], level, rng, hero_id))
        return out

    # ------------------------------------------------------------ save
    def arena_to_dict(self):
        return {'arena': self.arena}

    def arena_from_dict(self, d):
        self.init_arena()
        self.arena.update(d.get('arena', {}))
