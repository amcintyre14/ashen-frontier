"""The player's profile: owned heroes, party, stage stars, recruits, EXP.

Stars are judged by how many heroes fell: 0 = 3 stars, 1 = 2, 2+ = 1. A
stage unlocks once the stage before it has been cleared.
"""
import json
import os

from .combat import Battle
from .data import load
from .units import LEVEL_CAP, hero_role, make_hero, unlocked_abilities, \
    unlocked_traits

PARTY_SIZE = 4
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


def starters():
    return [hid for hid, h in load('heroes').items() if h['starter']]


class Profile:
    def __init__(self, starter):
        self.heroes = {starter: {'level': 1, 'exp': 0}}
        self.party = [starter]
        self.stars = {}             # stage id -> best stars
        self.starter = starter
        self.pending_recruit = None  # 'common' or 'starter' after a first clear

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

    def level_cap(self):
        nxt = self.next_stage() or all_stages()[-1]['id']
        return min(LEVEL_CAP, world_of(nxt)['level_cap'])

    def total_stars(self, world_id=None):
        stages = all_stages() if world_id is None else next(
            w for w in load('campaign')['worlds'] if w['id'] == world_id)['stages']
        return sum(self.stars.get(s['id'], 0) for s in stages)

    # ------------------------------------------------------------ battle
    def start_battle(self, stage_id, seed=None):
        units = [make_hero(hid, self.heroes[hid]['level']) for hid in self.party]
        return Battle(units, stage(stage_id), seed=seed)

    def finish_battle(self, stage_id, battle):
        """Apply rewards. Returns a summary dict for the results screen."""
        st = stage(stage_id)
        summary = {'result': battle.result, 'stars': battle.stars,
                   'fallen': battle.fallen, 'exp': 0, 'levels': [],
                   'first_clear': False, 'new_best': False, 'recruit': None}
        if battle.result != 'victory':
            return summary
        best = self.stars.get(stage_id, 0)
        summary['first_clear'] = best == 0
        summary['new_best'] = battle.stars > best
        self.stars[stage_id] = max(best, battle.stars)
        if summary['first_clear'] and st.get('recruit'):
            self.pending_recruit = st['recruit']
            summary['recruit'] = st['recruit']
        summary['exp'] = st['exp']
        for hid in self.party:
            for lv in self.add_exp(hid, st['exp']):
                summary['levels'].append((hid, lv, self.unlocks_at(hid, lv)))
        return summary

    # ------------------------------------------------------------ heroes
    def add_exp(self, hero_id, amount):
        h = self.heroes[hero_id]
        cap = self.level_cap()
        gained = []
        if h['level'] >= cap:
            return gained
        h['exp'] += amount
        while h['level'] < cap and h['exp'] >= exp_to_next(h['level']):
            h['exp'] -= exp_to_next(h['level'])
            h['level'] += 1
            gained.append(h['level'])
        if h['level'] >= cap:
            h['exp'] = 0
        return gained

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

    def recruit_options(self):
        heroes = load('heroes')
        if self.pending_recruit == 'starter':
            return [h for h in starters() if h not in self.heroes]
        if self.pending_recruit == 'common':
            roles = {hero_role(h) for h in self.heroes}
            commons = [h for h, d in heroes.items()
                       if not d['starter'] and h not in self.heroes]
            missing = [h for h in commons if hero_role(h) not in roles]
            return missing or commons
        return []

    def recruit(self, hero_id):
        if hero_id not in self.recruit_options():
            return False
        level = max(h['level'] for h in self.heroes.values())
        self.heroes[hero_id] = {'level': level, 'exp': 0}
        if len(self.party) < PARTY_SIZE:
            self.party.append(hero_id)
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
                'pending_recruit': self.pending_recruit}

    @classmethod
    def from_dict(cls, d):
        p = cls(d['starter'])
        p.heroes = d['heroes']
        p.party = d['party']
        p.stars = d.get('stars', {})
        p.pending_recruit = d.get('pending_recruit')
        return p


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
