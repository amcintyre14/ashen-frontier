"""Auto-battle: picks an ability and target for a hero, by priority.

1. Heal anyone below HEAL_AT with a heal ability.
2. Tanks keep enemies Taunted (a stance when 2+ enemies are free).
3. Buffs when no ally already has them.
4. Area attacks when 2+ enemies are alive.
5. Otherwise the basic ability on the best target.
"""
from .data import load

HEAL_AT = 0.55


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

    # 1. heal
    if 'heal' in by_ai and hurt.hp / hurt.max_hp < HEAL_AT:
        return by_ai['heal'][0], hurt

    # 2. taunt
    untaunted = [e for e in foes if not _taunted_by(e, unit)]
    if 'stance' in by_ai and len(untaunted) >= 2:
        return by_ai['stance'][0], None
    if 'taunt' in by_ai:
        if untaunted:
            target = max(untaunted, key=lambda e: e.stat('atk') + e.stat('mag'))
        else:
            target = _weakest(foes)
        return by_ai['taunt'][0], target

    # 3. buffs nobody has yet
    for a in by_ai.get('buff', []):
        statuses = {e['status'] for e in abilities[a]['effects']
                    if e['type'] == 'buff'}
        if not any(h.has(s) for h in allies for s in statuses):
            return a, None

    # 4. area damage
    if 'aoe' in by_ai and len(foes) >= 2:
        return by_ai['aoe'][0], None

    # 5. basic
    for a in ready:
        ab = abilities[a]
        if ab['target'] == 'enemy':
            return a, _weakest(foes)
    a = ready[0]
    return a, (hurt if abilities[a]['target'] == 'ally' else None)


def _taunted_by(enemy, unit):
    s = enemy.status('taunt')
    return bool(s and s['source'] is unit)


def _weakest(foes):
    return min(foes, key=lambda e: e.hp)
