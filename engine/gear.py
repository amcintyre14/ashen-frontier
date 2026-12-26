"""Gear: making items, naming them, what they add to a hero, and drops.

An item is a plain dict so it saves as JSON:
    {'id': 7, 'slot': 'body', 'kind': None, 'rarity': 'uncommon',
     'level': 4, 'name': 'Tempered Brigandine',
     'main': ['hp', 18], 'bonus': [['spd', 1]]}
'kind' is the weapon kind for weapons (a class can only wield its own
kind) and None for everything else. Numbers live in data/gear.json.
"""
from .data import load

COMPARE_LEVEL = 10      # stats are compared at their value for this level
RARITY_ORDER = ('common', 'uncommon', 'rare', 'epic', 'legendary')


def cfg():
    return load('gear')


def slot_order():
    return cfg()['slot_order']


def stat_unit(stat, level):
    s = cfg()['stats'][stat]
    return s['base'] + s['per_level'] * level


def round_stat(stat, value):
    if cfg()['stats'][stat]['pct']:
        return round(value, 3)
    return max(1, int(round(value)))


def class_weapon(hero_id):
    return load('classes')[load('heroes')[hero_id]['class']]['weapon']


def can_use(hero_id, item):
    return item['slot'] != 'weapon' or item['kind'] == class_weapon(hero_id)


def make_item(item_id, slot, rarity, level, rng, kind=None):
    c = cfg()
    lo, hi = c['roll']
    mult = load('rarities')[rarity]['gear_mult']
    sdef = c['slots'][slot]
    main = rng.choice(sdef['main'])
    value = stat_unit(main, level) * mult * rng.uniform(lo, hi)
    pool = [s for s in c['stats'] if s != main]
    bonus = []
    for stat in rng.sample(pool, load('rarities')[rarity]['gear_bonus_stats']):
        v = stat_unit(stat, level) * mult * c['bonus_share'] * rng.uniform(lo, hi)
        bonus.append([stat, round_stat(stat, v)])
    if slot == 'weapon':
        kind = kind or rng.choice(sorted(c['weapon_kinds']))
        base = rng.choice(c['weapon_kinds'][kind]['bases'])
    else:
        kind = None
        base = rng.choice(sdef['bases'])
    name = '{} {}'.format(rng.choice(c['prefixes'][rarity]), base)
    return {'id': item_id, 'slot': slot, 'kind': kind, 'rarity': rarity,
            'level': level, 'name': name,
            'main': [main, round_stat(main, value)], 'bonus': bonus}


def enhance_mult(item):
    e = load('rewards')['enhance']
    return 1 + e['stat_pct_per_level'] * item.get('enh', 0)


def item_stats(item):
    """All stats on an item as {stat: value}, including its +N enhance."""
    out = {}
    mult = enhance_mult(item)
    for stat, v in [item['main']] + item['bonus']:
        if mult != 1:
            v = round_stat(stat, v * mult)
        out[stat] = out.get(stat, 0) + v
    return out


def display_name(item):
    return ('+{} '.format(item['enh']) if item.get('enh') else '') + item['name']


def scrap_value(item):
    """Gold for scrapping an item."""
    r = load('rewards')
    gold = r['scrap_gold'][item['rarity']] * item['level']
    spent = 0
    for n in range(item.get('enh', 0)):
        spent += enhance_cost(dict(item, enh=n))
    return int(gold + r['scrap_refund'] * spent)


def enhance_cost(item):
    """Gold to take an item from +n to +n+1, or None at the max."""
    e = load('rewards')['enhance']
    n = item.get('enh', 0)
    if n >= e['max']:
        return None
    return int(round((e['gold_base'] + e['gold_per_item_level'] * item['level'])
                     * (n + 1) * e['rarity_cost'][item['rarity']]))


def gear_totals(items):
    out = {}
    for it in items:
        for stat, v in item_stats(it).items():
            out[stat] = out.get(stat, 0) + v
    return out


def format_stat(stat, value, attack_stat=None):
    s = cfg()['stats'][stat]
    name = s['name']
    if stat == 'power' and attack_stat:
        name = 'MAG' if attack_stat == 'mag' else 'ATK'
    if s['pct']:
        return '+{:.1f}% {}'.format(value * 100, name).replace('.0%', '%')
    return '+{} {}'.format(value, name)


def score(item, role):
    """How good an item is for a role (used by auto-equip and sorting)."""
    weights = cfg()['role_weights'].get(role, {})
    total = 0.0
    for stat, v in item_stats(item).items():
        total += v / stat_unit(stat, COMPARE_LEVEL) * weights.get(stat, 0.5)
    return total


# ---------------------------------------------------------------- drops
def stage_type(stage, is_last):
    if stage.get('boss'):
        return 'mega' if is_last else 'boss'
    return 'normal'


def roll_rarity(weights, rng):
    names = [r for r in RARITY_ORDER if weights.get(r)]
    total = sum(weights[r] for r in names)
    x = rng.uniform(0, total)
    for r in names:
        x -= weights[r]
        if x <= 0:
            return r
    return names[-1]


def roll_drops(stage, kind_of_stage, party_kinds, first_clear, stars, rng):
    """Return a list of (slot, rarity, level, kind) to make into items.
    Weapons are always a kind someone in the party can use."""
    d = cfg()['drops']
    table = d[kind_of_stage]
    count = table['guaranteed'] + sum(1 for c in table['chances']
                                      if rng.random() < c)
    if first_clear:
        count += d['first_clear_bonus']
    weights = dict(table['rarity'])
    if stars == 3 and 'rare' in weights:
        weights['rare'] *= d['three_star_rare_mult']
    out = []
    for _ in range(count):
        slot = rng.choice(slot_order())
        kind = rng.choice(sorted(set(party_kinds))) if slot == 'weapon' else None
        out.append((slot, roll_rarity(weights, rng), stage['level'], kind))
    return out
