"""The player's profile: owned heroes, party, stage stars, recruits, EXP.

Stars are judged by how many heroes fell: 0 = 3 stars, 1 = 2, 2+ = 1. A
stage unlocks once the stage before it has been cleared.
"""
import json
import os
import random

from . import gear as G
from .combat import Battle
from .data import load
from .economy import EconomyMixin
from .arena import ArenaMixin
from .hub import HubMixin
from .team import TeamMixin
from .units import (LEVEL_CAP, hero_role, make_hero, unlocked_abilities,
                    unlocked_traits)

PARTY_SIZE = 5
EXP_BASE = 40             # EXP to next level = EXP_BASE * level ** EXP_POWER
EXP_POWER = 1.5


def exp_to_next(level):
    return int(round(EXP_BASE * level ** EXP_POWER))


def all_stages():
    return [s for w in load('campaign')['worlds'] for s in w['stages']]


def stage(stage_id):
    return next(s for s in all_stages() if s['id'] == stage_id)


def world_of(stage_id):
    return next(w for w in load('campaign')['worlds']
                if any(s['id'] == stage_id for s in w['stages']))


def story_recruits(starter):
    return load('campaign')['story_recruits'].get(starter, [])


def starters():
    return [hid for hid, h in load('heroes').items() if h['starter']]


class Profile(EconomyMixin, HubMixin, ArenaMixin, TeamMixin):
    def __init__(self, starter):
        self.heroes = {starter: {'level': 1, 'exp': 0, 'gear': {}}}
        self.party = [starter]
        self.stars = {}             # stage id -> best stars
        self.starter = starter
        self.pending_recruit = None  # 'starter' after clearing the mega boss
        self.pending_join = None     # hero id to announce after a story join
        self.items = {}              # item id -> item dict (the bag)
        self.next_item_id = 1
        self.init_wallet()           # gold, gems, tomes; soul stones
        self.init_hub()              # daily goals, login, shop, bag, tips
        self.init_arena()            # rating, rivals, stone packs bought
        self.init_team()             # Team Level, Stamina

    # ------------------------------------------------------------ stages
    def unlocked(self, stage_id):
        ids = [s['id'] for s in all_stages()]
        i = ids.index(stage_id)
        return i == 0 or self.stars.get(ids[i - 1], 0) > 0

    def next_stage(self):
        for s in all_stages():
            if self.stars.get(s['id'], 0) == 0:
                return s['id'] if self.unlocked(s['id']) else None
        return None

    def story_cap(self):
        """The highest hero level the story so far allows."""
        nxt = self.next_stage() or all_stages()[-1]['id']
        return min(LEVEL_CAP, world_of(nxt)['level_cap'])

    def level_cap(self):
        """Heroes can't pass the Team Level or the story cap."""
        return min(self.story_cap(), self.team_level)

    def total_stars(self, world_id=None):
        stages = all_stages() if world_id is None else next(
            w for w in load('campaign')['worlds'] if w['id'] == world_id)['stages']
        return sum(self.stars.get(s['id'], 0) for s in stages)

    # ------------------------------------------------------------ battle
    def start_battle(self, stage_id, seed=None):
        units = [make_hero(hid, self.heroes[hid]['level'],
                           gear=self.gear_of(hid), rank=self.rank(hid),
                           ability_levels=self.heroes[hid].get(
                               'ability_levels'))
                 for hid in self.party]
        return Battle(units, stage(stage_id), seed=seed)

    def finish_battle(self, stage_id, battle, rng=None):
        """Apply rewards. Returns a summary dict for the results screen."""
        st = stage(stage_id)
        summary = {'result': battle.result, 'stars': battle.stars,
                   'fallen': battle.fallen, 'exp': 0, 'levels': [],
                   'first_clear': False, 'new_best': False, 'recruit': None,
                   'joined': None, 'loot': [], 'bag_full': 0,
                   'wallet': {}, 'star_gold': 0}
        if battle.result != 'victory':
            self.spend_stamina(load('team')['stamina']['defeat_cost'], summary)
            return summary
        self.spend_stamina(self.stage_cost(stage_id), summary)
        best = self.stars.get(stage_id, 0)
        summary['first_clear'] = best == 0
        summary['new_best'] = battle.stars > best
        self.stars[stage_id] = max(best, battle.stars)
        rng = rng or random.Random()
        self.battle_rewards(st, summary, best, rng)
        self.give_loot(st, summary, rng)
        self.give_exp(st, summary)     # before anyone joins: a hero who
        # joins from this battle starts at level 1 with no EXP from it
        if summary['first_clear'] and st.get('recruit') == 'story':
            hid = self.next_story_recruit()
            if hid:
                self.add_hero(hid)
                self.pending_join = hid
                summary['joined'] = hid
        elif summary['first_clear'] and st.get('joins') \
                and st['joins'] not in self.heroes:
            self.add_hero(st['joins'])       # the same hero for every starter
            self.pending_join = st['joins']
            summary['joined'] = st['joins']
        elif summary['first_clear'] and st.get('recruit') == 'starter':
            self.pending_recruit = 'starter'
            summary['recruit'] = 'starter'
        self.count('wins')
        if st.get('boss'):
            self.count('boss_wins')
        if battle.stars == 3:
            self.count('three_star')
        return summary

    def give_exp(self, st, summary):
        """A win's EXP: full for the party, a share for resting heroes."""
        summary['exp'] = st['exp']
        resting = int(st['exp'] * load('rewards')['resting_exp_share'])
        summary['resting_exp'] = resting
        for hid in list(self.heroes):
            amount = st['exp'] if hid in self.party else resting
            for lv in self.add_exp(hid, amount):
                summary['levels'].append((hid, lv, self.unlocks_at(hid, lv)))

    # ------------------------------------------------------------ gear
    def give_loot(self, st, summary, rng):
        last = all_stages()[-1]['id'] == st['id'] or \
            world_of(st['id'])['stages'][-1]['id'] == st['id']
        kinds = [G.class_weapon(h) for h in self.party]
        drops = G.roll_drops(st, G.stage_type(st, last), kinds,
                             summary['first_clear'], battle_stars(summary),
                             rng)
        for slot, rarity, level, kind in drops:
            if len(self.items) >= self.bag_limit():
                summary['bag_full'] += 1
                continue
            item = G.make_item(self.next_item_id, slot, rarity, level, rng,
                               kind)
            self.next_item_id += 1
            self.items[item['id']] = item
            summary['loot'].append(item['id'])

    def gear_of(self, hero_id):
        """Items the hero has equipped, in slot order."""
        eq = self.heroes[hero_id].get('gear', {})
        return [self.items[eq[s]] for s in G.slot_order()
                if s in eq and eq[s] in self.items]

    def equipped(self, hero_id, slot):
        iid = self.heroes[hero_id].get('gear', {}).get(slot)
        return self.items.get(iid)

    def wearer(self, item_id):
        for hid, h in self.heroes.items():
            if item_id in h.get('gear', {}).values():
                return hid
        return None

    def items_for(self, hero_id, slot):
        """Bag items that fit this slot and hero, best first."""
        role = hero_role(hero_id)
        items = [it for it in self.items.values()
                 if it['slot'] == slot and G.can_use(hero_id, it)]
        return sorted(items, key=lambda it: -G.score(it, role))

    def equip(self, hero_id, item_id):
        """Put an item on a hero, taking it off whoever wore it."""
        item = self.items.get(item_id)
        if not item or not G.can_use(hero_id, item):
            return False
        other = self.wearer(item_id)
        if other:
            self.unequip(other, item['slot'])
        self.heroes[hero_id].setdefault('gear', {})[item['slot']] = item_id
        return True

    def unequip(self, hero_id, slot):
        self.heroes[hero_id].get('gear', {}).pop(slot, None)

    def unequip_all(self, hero_id):
        """Take off everything the hero wears; it all goes back in the bag.
        Returns how many items came off."""
        n = len(self.heroes[hero_id].get('gear', {}))
        self.heroes[hero_id]['gear'] = {}
        return n

    def discard(self, item_id):
        """Scrap an item for gold (returned). Locked items stay."""
        if item_id not in self.items or self.items[item_id].get('locked'):
            return 0
        self.count('scraps')
        hid = self.wearer(item_id)
        if hid:
            self.unequip(hid, self.items[item_id]['slot'])
        gold = G.scrap_value(self.items.pop(item_id))
        self.wallet['gold'] += gold
        return gold

    def unused(self, rarity):
        """Items of a rarity that nobody is wearing."""
        return [it for it in self.items.values()
                if it['rarity'] == rarity and not self.wearer(it['id'])
                and not it.get('locked')]

    def toggle_lock(self, item_id):
        item = self.items.get(item_id)
        if item:
            item['locked'] = not item.get('locked')
        return bool(item and item['locked'])

    def scrap_unused(self, rarity):
        """Scrap every unworn item of a rarity. Returns (count, gold)."""
        items = self.unused(rarity)
        gold = sum(self.discard(it['id']) for it in items)
        return len(items), gold

    def auto_equip(self, hero_id):
        """Equip the best free item in every slot (never takes gear off
        another hero). Returns how many slots changed."""
        role = hero_role(hero_id)
        changed = 0
        for slot in G.slot_order():
            current = self.equipped(hero_id, slot)
            best = current
            for it in self.items_for(hero_id, slot):
                if self.wearer(it['id']) not in (None, hero_id):
                    continue
                if best is None or G.score(it, role) > G.score(best, role):
                    best = it
            if best is not current:
                self.equip(hero_id, best['id'])
                changed += 1
        return changed

    # ------------------------------------------------------------ heroes
    def add_exp(self, hero_id, amount):
        """Add EXP and level up, up to the cap. At the story cap EXP stops;
        a hero held back by the Team Level keeps earning EXP until one short
        of the next level, so they level as soon as the team does."""
        h = self.heroes[hero_id]
        cap, story = self.level_cap(), self.story_cap()
        gained = []
        if h['level'] >= story:
            h['exp'] = 0
            return gained
        h['exp'] += amount
        while h['level'] < cap and h['exp'] >= exp_to_next(h['level']):
            h['exp'] -= exp_to_next(h['level'])
            h['level'] += 1
            gained.append(h['level'])
        if h['level'] >= story:
            h['exp'] = 0
        elif h['level'] >= cap:
            h['exp'] = min(h['exp'], exp_to_next(h['level']) - 1)
        return gained

    def held_by_team(self, hero_id):
        """True if the hero has all the EXP they can hold and only the Team
        Level stops them levelling."""
        h = self.heroes[hero_id]
        return h['level'] >= self.level_cap() and \
            h['level'] < self.story_cap() and \
            h['exp'] >= exp_to_next(h['level']) - 1

    @staticmethod
    def unlocks_at(hero_id, level):
        names = []
        for a in unlocked_abilities(hero_id, level):
            if a not in unlocked_abilities(hero_id, level - 1):
                names.append(load('abilities')[a]['name'])
        for t in unlocked_traits(hero_id, level):
            if t not in unlocked_traits(hero_id, level - 1):
                names.append(load('traits')[t]['name'])
        return names

    def next_story_recruit(self):
        """The next fixed recruit for this starter that hasn't joined yet."""
        for hid in story_recruits(self.starter):
            if hid not in self.heroes:
                return hid
        return None

    def add_hero(self, hero_id):
        """A new hero always starts at level 1."""
        self.heroes[hero_id] = {'level': 1, 'exp': 0, 'gear': {}}
        if len(self.party) < PARTY_SIZE:
            self.party.append(hero_id)

    def recruit_options(self):
        if self.pending_recruit == 'starter':
            return [h for h in starters() if h not in self.heroes]
        return []

    def recruit(self, hero_id):
        if hero_id not in self.recruit_options():
            return False
        self.add_hero(hero_id)
        self.pending_recruit = None
        return True

    def set_party(self, hero_ids):
        hero_ids = [h for h in hero_ids if h in self.heroes][:PARTY_SIZE]
        if hero_ids:
            self.party = hero_ids

    # ------------------------------------------------------------ save
    def to_dict(self):
        return {'heroes': self.heroes, 'party': self.party,
                'stars': self.stars, 'starter': self.starter,
                'pending_recruit': self.pending_recruit,
                'pending_join': self.pending_join,
                'items': list(self.items.values()),
                'next_item_id': self.next_item_id,
                **self.wallet_to_dict(), **self.hub_to_dict(),
                **self.arena_to_dict(), **self.team_to_dict()}

    @classmethod
    def from_dict(cls, d):
        known = load('heroes')
        p = cls(d['starter'])
        # Drop heroes that no longer exist (older saves).
        p.heroes = {h: v for h, v in d['heroes'].items() if h in known}
        p.party = [h for h in d['party'] if h in p.heroes] or [p.starter]
        p.stars = d.get('stars', {})
        p.pending_recruit = d.get('pending_recruit')
        if p.pending_recruit not in (None, 'starter'):
            p.pending_recruit = None
        p.pending_join = d.get('pending_join')
        if p.pending_join not in p.heroes:
            p.pending_join = None
        slots = load('gear')['slots']
        p.items = {it['id']: it for it in d.get('items', [])
                   if it.get('slot') in slots}
        p.next_item_id = max([d.get('next_item_id', 1)] +
                             [i + 1 for i in p.items])
        for hid, h in p.heroes.items():      # drop gear that no longer fits
            eq = h.get('gear', {})
            h['gear'] = {s: i for s, i in eq.items()
                         if i in p.items and p.items[i]['slot'] == s
                         and G.can_use(hid, p.items[i])}
        p.wallet_from_dict(d)
        p.hub_from_dict(d)
        p.arena_from_dict(d)
        p.team_from_dict(d)
        return p


def battle_stars(summary):
    return summary['stars'] if summary['result'] == 'victory' else 0


def save_profile(profile, path):
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(profile.to_dict(), f, indent=2)
    os.replace(tmp, path)


def load_profile(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8') as f:
        return Profile.from_dict(json.load(f))
