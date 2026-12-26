"""Heroes and enemies as battle units, built from data."""
from .data import load

CORE = ('hp', 'atk', 'mag', 'def', 'res', 'spd')
SECONDARY = ('crit', 'crit_dmg', 'acc', 'eva', 'ehit', 'eres', 'heal_bonus')
GROWTH_PER_LEVEL = 0.09     # each level adds 9% of the level 1 value
LEVEL_CAP = 50
BASIC_ATTACK = 'attack'

ROLE_NAMES = {'tank': 'Tank', 'striker': 'Striker', 'support': 'Support',
              'healer': 'Healer'}


def grow(value, level):
    return value * (1 + GROWTH_PER_LEVEL * (level - 1))


def hero_stats(hero_id, level, gear=(), rank=0):
    """Final stats for a hero at a level, including passive stat traits,
    any equipped gear (a list of item dicts) and ascension rank (promotions
    so far: a 3-star hero has rank 2)."""
    hero = load('heroes')[hero_id]
    base = load('classes')[hero['class']]['stats']
    mult = load('rarities')[hero['rarity']]['hero_mult']
    mult *= 1 + load('rewards')['ascension']['stat_pct_per_star'] * rank
    stats = {}
    for s in CORE:
        stats[s] = grow(base[s], level) * mult
    for s in SECONDARY:
        stats[s] = base.get(s, 0.0)
    for trait_id in unlocked_traits(hero_id, level):
        t = load('traits')[trait_id]
        if t['type'] == 'stat':
            for m in t.get('mods', [t]):
                if 'pct' in m:
                    stats[m['stat']] *= 1 + m['pct']
                else:
                    stats[m['stat']] += m['flat']
    if gear:
        from .gear import gear_totals
        attack_stat = load('classes')[hero['class']]['attack_stat']
        for stat, v in gear_totals(gear).items():
            stats[attack_stat if stat == 'power' else stat] += v
    for s in CORE:
        stats[s] = int(round(stats[s]))
    return stats


def unlocked_abilities(hero_id, level):
    return [a for a, lv in load('heroes')[hero_id]['abilities'] if lv <= level]


def unlocked_traits(hero_id, level):
    return [t for t, lv in load('heroes')[hero_id]['traits'] if lv <= level]


def playable(ability_id):
    return bool(load('abilities')[ability_id].get('effects'))


def short_name(hero_id):
    hero = load('heroes')[hero_id]
    return hero.get('short') or hero['name'].split()[0]


def hero_role(hero_id):
    return load('classes')[load('heroes')[hero_id]['class']]['role']


class Unit:
    """One fighter in a battle."""

    def __init__(self, uid, name, icon, stats, abilities, is_hero, level,
                 traits=(), boss=False, elite=False, source_id=None):
        self.uid = uid
        self.name = name
        self.icon = icon
        self.base = dict(stats)
        self.max_hp = stats['hp']
        self.hp = self.max_hp
        self.abilities = list(abilities)
        self.cooldowns = {a: 0 for a in self.abilities}
        self.is_hero = is_hero
        self.level = level
        self.traits = list(traits)
        self.boss = boss
        self.elite = elite
        self.source_id = source_id      # hero or enemy id in data
        self.statuses = []              # dicts: kind, turns, ...
        self.fallen = False
        self.enraged = False
        self.enrage_below = None
        self.enrage_pct = 0.0
        self.attack_stat = 'atk'        # stat used by the normal Attack
        self.ability_levels = {}        # ability id -> level (1 if absent)

    @property
    def alive(self):
        return self.hp > 0

    def stat(self, name):
        """Current stat including buffs and debuffs."""
        value = self.base[name]
        if name in CORE:
            mod = sum(s['pct'] for s in self.statuses
                      if s.get('stat') == name and 'pct' in s)
            if name == 'atk' and self.enraged:
                mod += self.enrage_pct
            return max(1.0, value * (1 + mod))
        return value + sum(s['flat'] for s in self.statuses
                           if s.get('stat') == name and 'flat' in s)

    def trait(self, kind):
        """The first of this unit's traits of a type, as data, or None."""
        traits = load('traits')
        return next((traits[t] for t in self.traits
                     if traits[t]['type'] == kind), None)

    def debuffs(self):
        return [s for s in self.statuses if s.get('debuff')]

    def has(self, kind):
        return any(s['kind'] == kind for s in self.statuses)

    def status(self, kind):
        return next((s for s in self.statuses if s['kind'] == kind), None)

    @property
    def shield(self):
        s = self.status('shield')
        return s['amount'] if s else 0

    def __repr__(self):
        return '<{} {}/{}>'.format(self.name, self.hp, self.max_hp)


def make_hero(hero_id, level, uid=None, gear=(), rank=0, ability_levels=None):
    hero = load('heroes')[hero_id]
    abilities = [a for a in unlocked_abilities(hero_id, level) if playable(a)]
    abilities.append(BASIC_ATTACK)     # every hero can always attack
    unit = Unit(uid or hero_id, short_name(hero_id), hero['icon'],
                hero_stats(hero_id, level, gear, rank), abilities, True, level,
                traits=unlocked_traits(hero_id, level), source_id=hero_id)
    unit.ability_levels = dict(ability_levels or {})
    unit.attack_stat = load('classes')[hero['class']]['attack_stat']
    return unit


def make_enemy(enemy_id, level, elite=False, uid=None):
    e = load('enemies')[enemy_id]
    mults = load('campaign')['elite'] if elite else {}
    stats = {}
    for s in CORE:
        stats[s] = int(round(grow(e['stats'][s], level) * mults.get(s, 1.0)))
    for s in SECONDARY:
        stats[s] = e['stats'].get(s, 0.0)
    name = ('Elite ' if elite else '') + e['name']
    unit = Unit(uid or enemy_id, name, e['icon'], stats, e['abilities'], False,
                level, boss=e.get('boss', False), elite=elite,
                source_id=enemy_id)
    enrage = e.get('enrage')
    unit.enrage_below = enrage['below'] if enrage else None
    unit.enrage_pct = enrage['atk_pct'] if enrage else 0.0
    return unit
