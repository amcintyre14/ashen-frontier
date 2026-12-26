"""Auto-battle: picks an ability and target for a hero, by priority.

1. Heal anyone below HEAL_AT with a single-target heal.
2. Cleanse: remove debuffs (one ally, or the whole party when 2+ have
   them); group heals when 2+ allies are hurt.
3. Tanks keep enemies Taunted (a stance when 2+ enemies are free).
4. Guards (shields, evasion) when the hero is hurt.
5. Buffs when no ally already has them; a single-ally buff goes on the
   hardest hitter.
6. Crowd control (Sleep) when 2+ enemies could fall asleep; area debuffs
   when 2+ enemies (or a boss) are free of them.
7. Burst abilities whenever ready; area attacks when 2+ enemies are alive.
8. Otherwise the basic ability on the best target.
"""
from .data import load

HEAL_AT = 0.55
GROUP_HEAL_AT = 0.70     # group heals when 2+ allies are below this
GUARD_AT = 0.75          # guards when the hero is below this


def choose(battle, unit):
    """Return (ability_id, target) for the hero whose turn it is."""
    abilities = load('abilities')
    ready = [a for a in unit.abilities if battle.ready(unit, a)]
    by_ai = {}
    for a in ready:
        by_ai.setdefault(abilities[a]['ai'], []).append(a)

    allies = battle.living(battle.heroes)
    foes = battle.living(battle.enemies)
    hurt = min(allies, key=lambda h: h.hp / h.max_hp)
    low = [h for h in allies if h.hp / h.max_hp < GROUP_HEAL_AT]
    debuffed = [h for h in allies if h.debuffs()]

    # 1. heal one ally
    if 'heal' in by_ai and hurt.hp / hurt.max_hp < HEAL_AT:
        return by_ai['heal'][0], hurt

    # 2. cleanse and group heals
    if 'cleanse_all' in by_ai and (len(debuffed) >= 2 or len(low) >= 2):
        return by_ai['cleanse_all'][0], None
    if 'cleanse' in by_ai:
        if debuffed:
            return by_ai['cleanse'][0], max(debuffed,
                                            key=lambda h: len(h.debuffs()))
        if hurt.hp / hurt.max_hp < HEAL_AT:
            return by_ai['cleanse'][0], hurt
    if 'heal_all' in by_ai and (len(low) >= 2 or (
            any(e.has('charging') for e in foes)
            and sum(h.hp / h.max_hp for h in allies) / len(allies) < 0.85)):
        return by_ai['heal_all'][0], None

    # 3. taunt
    untaunted = [e for e in foes if not _taunted_by(e, unit)]
    if 'stance' in by_ai and len(untaunted) >= 2:
        return by_ai['stance'][0], None
    if 'taunt' in by_ai:
        if untaunted:
            target = max(untaunted, key=lambda e: e.stat('atk') + e.stat('mag'))
        else:
            target = _weakest(foes)
        return by_ai['taunt'][0], target

    # 4. guard yourself when hurt, or when a boss is about to unleash
    bracing = any(e.has('charging') for e in foes)
    if unit.hp / unit.max_hp < GUARD_AT or bracing:
        for a in by_ai.get('guard', []):
            if not any(unit.has(s) for s in _statuses(abilities[a])):
                return a, None

    # 5. buffs nobody has yet
    for a in by_ai.get('buff', []):
        statuses = _statuses(abilities[a])
        if not any(h.has(s) for h in allies for s in statuses):
            return a, None
    for a in by_ai.get('buff_one', []):
        statuses = _statuses(abilities[a])
        free = [h for h in allies if not any(h.has(s) for s in statuses)]
        if free and foes:
            return a, max(free, key=lambda h: h.stat(h.attack_stat))

    # 6. crowd control and debuffs
    for a in by_ai.get('debuff_all', []):
        statuses = {e['status'] for e in abilities[a]['effects']
                    if e['type'] == 'debuff'}
        free = [e for e in foes if not any(e.has(s) for s in statuses)]
        if len(free) >= 2 or any(e.boss for e in free):
            return a, None
    if 'control' in by_ai:
        awake = [e for e in foes if not e.boss and not e.has('sleep')]
        if len(awake) >= 2:
            return by_ai['control'][0], None

    # 7. burst and area damage
    for a in by_ai.get('burst', []):
        ab = abilities[a]
        if ab['target'] != 'enemy':
            return a, None
        prefer = [e for e in foes if ab.get('prefer') and e.has(ab['prefer'])]
        return a, _weakest(prefer or foes)
    if 'aoe' in by_ai and len(foes) >= 2:
        return by_ai['aoe'][0], None

    # 8. basic
    for a in ready:
        ab = abilities[a]
        if ab['target'] == 'enemy' and ab['ai'] not in ('control',):
            return a, _weakest(foes)
    a = ready[0]
    return a, (hurt if abilities[a]['target'] == 'ally' else None)


def _statuses(ability):
    """Status kinds an ability puts on its targets (to avoid recasting)."""
    out = set()
    for e in ability['effects']:
        if e['type'] in ('buff', 'retaliate'):
            out.add(e['status'])
        elif e['type'] == 'shield':
            out.add('shield')
    return out


def _taunted_by(enemy, unit):
    s = enemy.status('taunt')
    return bool(s and s['source'] is unit)


def _weakest(foes):
    return min(foes, key=lambda e: e.hp)
