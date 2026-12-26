"""Balance report: plays every stage many times with auto-battle and prints
clear rate, star split and fight length for each starter's likely parties.

Run from the repo root:
    python tools/balance_report.py [fights_per_party] [level_offset] [gear] [world]
gear = common, uncommon or rare dresses every hero in a full set of that
rarity at the stage's level ('-' or left out: no gear). world = 1, 2...
to report only that world's stages.
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine.auto import choose  # noqa: E402
from engine.campaign import all_stages, starters, story_recruits  # noqa: E402
from engine.combat import Battle  # noqa: E402
from engine import gear as G  # noqa: E402
from engine.units import make_hero  # noqa: E402

MAX_TURNS = 400

TARGETS = {
    'normal_clear': 0.90,
    'boss_clear': 0.75,
    'three_star': 0.60,
}


def parties_for(starter, stage_index):
    """The parties you can have when reaching this stage (index 0 = stage
    1-1). Story recruits join after 1-1 and 1-2 and are fixed per starter;
    after 1-9 you also recruit one of the other starters (any of the three,
    so each is tried), and Tamsin makes it five after 2-2."""
    joined = story_recruits(starter)[:min(stage_index, 2)]
    if stage_index < 9:
        return [[starter] + joined]
    tamsin = ['tamsin'] if stage_index >= 11 else []     # joins after 2-2
    return [[starter] + joined + [other] + tamsin for other in starters()
            if other != starter]


def gear_set(hero_id, level, rarity, rng):
    if not rarity:
        return ()
    return [G.make_item(0, slot, rarity, level, rng, G.class_weapon(hero_id))
            for slot in G.slot_order()]


def run(party, level, stage, seed, gear=None):
    rng = random.Random(seed)
    units = [make_hero(h, level, gear=gear_set(h, level, gear, rng))
             for h in party]
    b = Battle(units, stage, seed=seed)
    steps = 0
    while not b.result and steps < MAX_TURNS:
        b.step()
        if b.awaiting:
            b.act(*choose(b, b.actor))
        steps += 1
    return b


def stage_stats(stage, parties, level, n, rng, gear=None):
    wins = 0
    stars = {1: 0, 2: 0, 3: 0}
    turns = []
    falls = {}
    for party in parties:
        for _ in range(n):
            b = run(party, level, stage, rng.random(), gear)
            turns.append(b.hero_turns)
            for h in b.heroes:
                if h.fallen:
                    falls[h.source_id] = falls.get(h.source_id, 0) + 1
            if b.result == 'victory':
                wins += 1
                stars[b.stars] += 1
    total = n * len(parties)
    return {'clear': wins / total, 'stars': stars, 'wins': wins,
            'turns': sum(turns) / len(turns), 'falls': falls}


def report(n=60, level_offset=0, seed=1, out=print, gear=None, world=None):
    rng = random.Random(seed)
    rows = []
    out('{:<5} {:<8} {:>3} {:>6} {:>6} {:>6} {:>6} {:>6}  {}'.format(
        'Stage', 'Starter', 'Lv', 'Clear', '3*', '2*', '1*', 'Turns',
        'Falls most'))
    for i, st in enumerate(all_stages()):
        if world and not st['id'].startswith(world + '-'):
            continue
        level = max(1, st['level'] + level_offset)
        for s in starters():
            r = stage_stats(st, parties_for(s, i), level, n, rng, gear)
            w = max(1, r['wins'])
            most = max(r['falls'], key=r['falls'].get) if r['falls'] else '-'
            out('{:<5} {:<8} {:>3} {:>5.0f}% {:>5.0f}% {:>5.0f}% {:>5.0f}% {:>6.1f}  {}'.format(
                st['id'], s, level, 100 * r['clear'],
                100 * r['stars'][3] / w, 100 * r['stars'][2] / w,
                100 * r['stars'][1] / w, r['turns'], most))
            rows.append((st, s, r))
        out('')
    return rows


if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    off = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    gear = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != '-' else None
    world = sys.argv[4] if len(sys.argv) > 4 else None
    report(n, off, gear=gear, world=world)
