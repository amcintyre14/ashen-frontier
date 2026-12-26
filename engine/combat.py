"""Turn-based combat.

Each round, every living unit acts once, fastest SPD first. A stage is 3
waves; HP, cooldowns and statuses carry over between waves.

The screen drives a battle by calling `step()` until `awaiting` is True
(a hero needs a command) or `result` is set, then `act(ability, target)`.
Everything worth animating is pushed onto `events`.
"""
import random

from .data import load
from .units import make_enemy

HIT_BASE = 0.95
HIT_MIN, HIT_MAX = 0.50, 1.00
DEBUFF_MIN, DEBUFF_MAX = 0.10, 1.00
DEF_K_BASE = 50          # K = DEF_K_BASE + DEF_K_PER_LEVEL * attacker level
DEF_K_PER_LEVEL = 10
VARIANCE = 0.05
SPEED_JITTER = 0.03      # turn order wobble so equal speeds don't always tie
LOWEST_HP_BIAS = 0.5     # chance an enemy goes for the most injured hero
LOG_LENGTH = 40


SCALED = {'damage': ('pct',), 'heal': ('pct',), 'dot': ('pct',),
          'shield': ('pct_maxhp',), 'heal_self': ('pct_maxhp',),
          'regen': ('min', 'max'), 'drain_heal': ('share',)}


def scaled_ability(ability, level):
    """The ability with its power raised for its level (1 = as written)."""
    if level <= 1:
        return ability
    mult = 1 + load('rewards')['ability_levels']['power_per_level'] * (level - 1)
    effects = []
    for eff in ability['effects']:
        keys = SCALED.get(eff['type'], ())
        if keys:
            eff = dict(eff)
            for k in keys:
                eff[k] = eff[k] * mult
        if eff['type'] == 'retaliate':
            eff = dict(eff, dot=dict(eff['dot'], pct=eff['dot']['pct'] * mult))
        effects.append(eff)
    return dict(ability, effects=effects)


def stars_for(fallen):
    if fallen == 0:
        return 3
    if fallen == 1:
        return 2
    return 1


class Battle:
    def __init__(self, heroes, stage, seed=None):
        self.rng = random.Random(seed)
        self.heroes = list(heroes)
        self.stage = stage
        self.enemies = []
        self.wave_index = -1
        self.queue = []
        self.round = 0
        self.actor = None
        self.awaiting = False
        self.result = None           # None, 'victory', 'defeat'
        self.events = []
        self.log = []
        self.hero_turns = 0
        self._uid = 0
        for h in self.heroes:
            self._battle_shield(h)
        self._next_wave()

    def _battle_shield(self, unit):
        for t in unit.traits:
            td = load('traits')[t]
            if td['type'] == 'battle_shield':
                self._add_status(unit, {'kind': 'shield',
                                        'amount': int(unit.max_hp * td['pct'])})

    # ---------------------------------------------------------- queries
    @property
    def fallen(self):
        return sum(1 for h in self.heroes if h.fallen)

    @property
    def stars(self):
        return stars_for(self.fallen) if self.result == 'victory' else 0

    @property
    def wave_count(self):
        return len(self.stage['waves'])

    def living(self, units):
        return [u for u in units if u.alive]

    def allies_of(self, unit):
        return self.heroes if unit.is_hero else self.enemies

    def foes_of(self, unit):
        return self.enemies if unit.is_hero else self.heroes

    def ability(self, ability_id):
        return load('abilities')[ability_id]

    def ready(self, unit, ability_id):
        return unit.cooldowns.get(ability_id, 0) == 0

    def valid_targets(self, unit, ability_id):
        kind = self.ability(ability_id)['target']
        if kind == 'enemy':
            return self.living(self.foes_of(unit))
        if kind == 'ally':
            return self.living(self.allies_of(unit))
        return []

    def needs_target(self, ability_id):
        return self.ability(ability_id)['target'] in ('enemy', 'ally')

    # ---------------------------------------------------------- flow
    def step(self):
        """Advance to the next turn. Enemies act at once; heroes wait."""
        if self.result or self.awaiting:
            return
        unit = self._next_actor()
        self.actor = unit
        self.events.append({'type': 'turn', 'unit': unit})
        self._start_turn(unit)
        if self.result:
            return
        if not unit.alive:
            return
        sleep = unit.status('sleep')
        if sleep:                      # asleep: lose this turn, then wake
            unit.statuses.remove(sleep)
            self._log('{} is asleep.'.format(unit.name))
            self.events.append({'type': 'asleep', 'unit': unit})
            self._end_turn(unit)
            return
        if unit.is_hero:
            self.awaiting = True
            return
        ability_id, target = self._enemy_choice(unit)
        if ability_id:
            self._use(unit, ability_id, target)
        self._end_turn(unit)
        self._telegraph(unit)

    def act(self, ability_id, target=None):
        """The waiting hero uses an ability. Returns False if not allowed."""
        unit = self.actor
        if not self.awaiting or self.result:
            return False
        if ability_id not in unit.abilities or not self.ready(unit, ability_id):
            return False
        if self.needs_target(ability_id):
            options = self.valid_targets(unit, ability_id)
            if target not in options:
                if target is not None or not options:
                    return False
                target = options[0]
        self.awaiting = False
        self.hero_turns += 1
        self._use(unit, ability_id, target)
        self._end_turn(unit)
        return True

    def _next_actor(self):
        while True:
            if not self.queue:
                self._new_round()
            unit = self.queue.pop(0)
            if unit.alive:
                return unit

    def _new_round(self):
        self.round += 1
        units = self.living(self.heroes) + self.living(self.enemies)
        self.queue = sorted(
            units, key=lambda u: u.stat('spd') * self.rng.uniform(
                1 - SPEED_JITTER, 1 + SPEED_JITTER), reverse=True)

    def _next_wave(self):
        self.wave_index += 1
        self.enemies = []
        if self.stage.get('team'):        # an arena rival team of heroes
            self.enemies = list(self.stage['team'])
            for e in self.enemies:
                self._battle_shield(e)
        for spec in self.stage['waves'][self.wave_index]:
            enemy_id, level = spec[0], spec[1]
            elite = len(spec) > 2 and spec[2] == 'elite'
            self.enemies.append(self._spawn(enemy_id, level, elite))
        self.queue = []
        self.events.append({'type': 'wave', 'index': self.wave_index})
        self._log('Wave {} of {}'.format(self.wave_index + 1, self.wave_count))
        for e in self.enemies:
            if e.boss:
                self.events.append({'type': 'boss', 'unit': e,
                                    'intro': load('enemies')[e.source_id]
                                    .get('intro', '')})

    def _spawn(self, enemy_id, level, elite=False):
        self._uid += 1
        e = make_enemy(enemy_id, level, elite, uid='e{}'.format(self._uid))
        for a in e.abilities:          # specials start on cooldown
            e.cooldowns[a] = self.ability(a)['cd']
        return e

    # ---------------------------------------------------------- turns
    def _start_turn(self, unit):
        for a in unit.cooldowns:
            unit.cooldowns[a] = max(0, unit.cooldowns[a] - 1)
        for s in list(unit.statuses):
            if 'dmg' in s and unit.alive:
                self._log('{} takes {} {} damage.'.format(
                    unit.name, s['dmg'], s['kind']))
                self._hurt(s.get('source'), unit, s['dmg'], s['kind'])
        regen = unit.status('regen')
        if regen and unit.alive:
            amount = max(1, int(round(unit.max_hp * self.rng.uniform(
                regen['min'], regen['max']) * (1 + regen.get('bonus', 0)))))
            # the healing is the caster's (for the battle log)
            healed = self._heal(regen.get('source') or unit, unit, amount,
                                quiet=True)
            if healed:
                self._log('{} regenerates {} HP.'.format(unit.name, healed))
        if unit.alive and unit.traits:
            self._turn_heal_traits(unit)
        self._after_action()

    def _end_turn(self, unit):
        for s in list(unit.statuses):
            if 'turns' not in s:
                continue
            if s.pop('fresh', False):
                continue
            s['turns'] -= 1
            if s['turns'] <= 0:
                unit.statuses.remove(s)
        self._after_action()

    def _turn_heal_traits(self, unit):
        traits = load('traits')
        for t in unit.traits:
            td = traits[t]
            if td['type'] != 'turn_heal':
                continue
            if td.get('condition') == 'taunting' and not any(
                    s.get('source') is unit
                    for e in self.living(self.foes_of(unit))
                    for s in e.statuses if s['kind'] == 'taunt'):
                continue
            allies = self.living(self.allies_of(unit))
            if td['scope'] == 'self':
                targets = [unit]
            elif td['scope'] == 'all':
                targets = allies
            else:
                targets = [min(allies, key=lambda h: h.hp / h.max_hp)]
            for h in targets:
                self._heal(unit, h, int(h.max_hp * td['pct']), quiet=True)

    def _after_action(self):
        if self.result:
            return
        if not self.living(self.heroes):
            self.result = 'defeat'
            self.awaiting = False
            self._log('The party has fallen.')
            self.events.append({'type': 'end', 'result': 'defeat'})
        elif not self.living(self.enemies):
            if self.wave_index + 1 < self.wave_count:
                self._next_wave()
            else:
                self.result = 'victory'
                self.awaiting = False
                if self.stage.get('team'):
                    self._log('Victory!')
                else:
                    self._log('Victory! {} star{}.'.format(
                        self.stars, '' if self.stars == 1 else 's'))
                self.events.append({'type': 'end', 'result': 'victory'})

    # ---------------------------------------------------------- abilities
    def _targets(self, unit, ability, target):
        kind = ability['target']
        if kind in ('enemy', 'ally'):
            return [target] if target is not None and target.alive else []
        if kind in ('all_enemies', 'random_enemies'):
            return self.living(self.foes_of(unit))
        if kind == 'all_allies':
            return self.living(self.allies_of(unit))
        return [unit]

    def ability_level(self, unit, ability_id):
        return unit.ability_levels.get(ability_id, 1)

    def cooldown(self, unit, ability_id):
        cfg = load('rewards')['ability_levels']
        cd = self.ability(ability_id)['cd']
        if cd > 1 and self.ability_level(unit, ability_id) >= cfg['cd_cut_at']:
            cd -= 1
        return cd

    def _use(self, unit, ability_id, target):
        ability = scaled_ability(self.ability(ability_id),
                                 self.ability_level(unit, ability_id))
        unit.cooldowns[ability_id] = self.cooldown(unit, ability_id)
        unit.statuses = [s for s in unit.statuses if s['kind'] != 'charging']
        targets = self._targets(unit, ability, target)
        taunt = unit.status('taunt')
        self.events.append({'type': 'action', 'unit': unit,
                            'ability': ability['name'],
                            'ability_id': ability_id, 'targets': targets,
                            'taunter': taunt['source'] if taunt and
                            taunt['source'].alive else None})
        has_damage = any(e['type'] == 'damage' for e in ability['effects'])
        landed = [] if has_damage else list(targets)
        dealt = 0
        for eff in ability['effects']:
            kind = eff['type']
            if kind == 'damage':
                hits = targets
                if eff.get('random_hits'):
                    hits = [None] * eff['random_hits']
                for t in hits:
                    if t is None:           # a random living foe per hit
                        foes = self.living(self.foes_of(unit))
                        if not foes:
                            break
                        t = self.rng.choice(foes)
                    amount = self._attack(unit, t, eff)
                    if amount is not None:
                        dealt += amount
                        if t not in landed:
                            landed.append(t)
            elif kind == 'sleep':
                for t in targets:
                    if not t.alive:
                        continue
                    if t.boss:
                        self._log('{} is immune to Sleep.'.format(t.name))
                    elif self._debuff_lands(unit, t, eff):
                        self._add_status(t, {'kind': 'sleep', 'debuff': True})
                        self._log('{} falls asleep.'.format(t.name))
            elif kind == 'cleanse':
                for t in targets:
                    bad = t.debuffs()
                    if bad:
                        t.statuses = [x for x in t.statuses if x not in bad]
                        self._log('{} is cleansed.'.format(t.name))
                        self.events.append({'type': 'cleanse', 'target': t})
            elif kind == 'heal_self':
                self._heal(unit, unit, int(unit.max_hp * eff['pct_maxhp']))
            elif kind == 'retaliate':
                self._add_status(unit, {'kind': eff['status'],
                                        'dot': eff['dot'],
                                        'turns': eff['turns']})
            elif kind in ('dot', 'debuff', 'taunt'):
                for t in landed:
                    if t.alive and self._debuff_lands(unit, t, eff):
                        self._apply_debuff(unit, t, eff)
            elif kind == 'taunt_all':
                for t in self.living(self.foes_of(unit)):
                    if self._debuff_lands(unit, t, eff):
                        self._apply_debuff(unit, t, dict(eff, type='taunt'))
            elif kind == 'parry':
                self._add_status(unit, {'kind': 'parry', 'chance': eff['chance'],
                                        'counter': eff['counter'],
                                        'turns': eff['turns']})
            elif kind == 'buff':
                extend = unit.trait('buff_extend')
                turns = eff['turns'] + (extend['turns'] if extend else 0)
                for t in targets:
                    st = {'kind': eff['status'], 'stat': eff['stat'],
                          'turns': turns}
                    if 'pct' in eff:
                        st['pct'] = eff['pct']
                    else:
                        st['flat'] = eff['flat']
                    self._add_status(t, st)
            elif kind == 'heal':
                triage = unit.trait('low_hp_heal')
                for t in targets:
                    amount = unit.stat(eff['stat']) * eff['pct'] \
                        * (1 + unit.stat('heal_bonus')) * self._variance()
                    if triage and t.alive and t.hp < t.max_hp * triage['below']:
                        amount *= 1 + triage['pct']
                    self._heal(unit, t, int(amount))
            elif kind == 'regen':
                for t in targets:
                    if t.alive:
                        self._add_status(t, {'kind': 'regen', 'min': eff['min'],
                                             'max': eff['max'],
                                             'bonus': unit.stat('heal_bonus'),
                                             'turns': eff['turns'],
                                             'source': unit})
            elif kind == 'drain_heal':
                allies = self.living(self.allies_of(unit))
                if dealt and allies:
                    t = min(allies, key=lambda h: h.hp / h.max_hp)
                    amount = dealt * eff['share'] * (1 + unit.stat('heal_bonus'))
                    self._heal(unit, t, int(amount))
            elif kind == 'shield':
                self._add_status(unit, {'kind': 'shield',
                                        'amount': int(unit.max_hp * eff['pct_maxhp'])})
            elif kind == 'summon':
                if len(self.living(self.enemies)) < eff['max_enemies']:
                    e = self._spawn(eff['enemy'], max(1, unit.level - 1))
                    self.enemies.append(e)
                    self._log('{} summons a {}.'.format(unit.name, e.name))
                    self.events.append({'type': 'summon', 'unit': e})

    def _attack(self, unit, target, eff):
        """Returns damage dealt, or None on a miss or parry."""
        if not target.alive:
            return None
        if eff['stat'] == 'main':
            eff = dict(eff, stat=unit.attack_stat)
        physical = eff['stat'] == 'atk'
        if physical:
            hit = HIT_BASE + unit.stat('acc') - target.stat('eva')
            riposte = target.trait('riposte')
            if self.rng.random() >= max(HIT_MIN, min(HIT_MAX, hit)):
                self._log('{} misses {}.'.format(unit.name, target.name))
                self.events.append({'type': 'miss', 'source': unit,
                                    'target': target})
                if riposte and target.alive and unit.alive:
                    self._counter(target, unit, riposte['dodge_counter'])
                return None
            parry = target.status('parry')
            if parry and self.rng.random() < parry['chance']:
                self._log('{} parries!'.format(target.name))
                self.events.append({'type': 'parry', 'unit': target})
                self._counter(target, unit, parry['counter'] + (
                    riposte['parry_bonus'] if riposte else 0))
                return None
        pct = eff['pct']
        bonus = eff.get('bonus_vs')
        if bonus and target.has(bonus['status']):
            pct *= 1 + bonus['pct']
        dmg, crit = self._damage_amount(unit, target, eff['stat'], pct,
                                        with_crit=True)
        kind = 'crit' if crit else ('phys' if physical else 'magic')
        guard = self._bodyguard_for(target)
        if guard:
            share = int(dmg * guard.trait('bodyguard')['share'])
            if share:
                dmg -= share
                self._log('{} shields {} and takes {}.'.format(
                    guard.name, target.name, share))
                self._hurt(unit, guard, share, kind)
        self._log('{} hits {} for {}{}.'.format(
            unit.name, target.name, dmg, ' (critical)' if crit else ''))
        self._hurt(unit, target, dmg, kind)
        fire = target.status('fire_shield')
        if fire and unit.alive:
            if self._debuff_lands(target, unit, {}):
                self._apply_debuff(target, unit, dict(fire['dot'], type='dot'))
        proc = unit.trait('proc_dot')
        if proc and target.alive and self.rng.random() < proc['chance']:
            if self._debuff_lands(unit, target, {}):
                self._apply_debuff(unit, target, dict(proc['dot'], type='dot'))
                self._log('{} is bleeding.'.format(target.name))
        return dmg

    def _counter(self, unit, target, pct):
        counter = self._damage_amount(unit, target, 'atk', pct)
        self._log('{} counters {} for {}.'.format(unit.name, target.name,
                                                  counter))
        self._hurt(unit, target, counter, 'counter')

    def _bodyguard_for(self, target):
        """An ally with Bodyguard who takes a share of hits on the most
        injured ally, if this target is that ally."""
        allies = self.living(self.allies_of(target))
        if target is not min(allies, key=lambda h: h.hp / h.max_hp):
            return None
        return next((h for h in allies if h is not target
                     and h.trait('bodyguard')), None)

    def _damage_amount(self, unit, target, stat, pct, with_crit=False):
        physical = stat == 'atk'
        defense = target.stat('def' if physical else 'res')
        k = DEF_K_BASE + DEF_K_PER_LEVEL * unit.level
        dmg = unit.stat(stat) * pct * k / (k + defense) * self._variance()
        for st in target.statuses:      # e.g. Searing: Burning foes take more
            dmg *= 1 + st.get('vuln', 0)
        catalyst = unit.trait('debuffed_bonus')
        if catalyst and target.debuffs():
            dmg *= 1 + catalyst['pct']
        execute = unit.trait('execute_bonus')
        if execute and target.hp < target.max_hp * execute['below']:
            dmg *= 1 + execute['pct']
        crit = False
        if with_crit and self.rng.random() < unit.stat('crit'):
            crit = True
            dmg *= unit.stat('crit_dmg')
        dmg = max(1, int(round(dmg)))
        return (dmg, crit) if with_crit else dmg

    def _hurt(self, source, target, amount, kind):
        shield = target.status('shield')
        absorbed = 0
        if shield:
            absorbed = min(shield['amount'], amount)
            shield['amount'] -= absorbed
            if shield['amount'] <= 0:
                target.statuses.remove(shield)
        target.hp = max(0, target.hp - (amount - absorbed))
        sleep = target.status('sleep')
        if sleep and amount > 0:
            target.statuses.remove(sleep)
            self._log('{} wakes up.'.format(target.name))
        self.events.append({'type': 'damage', 'source': source,
                            'target': target, 'amount': amount, 'kind': kind,
                            'absorbed': absorbed, 'hp': target.hp})
        if not target.is_hero and target.enrage_below and not target.enraged \
                and target.alive and target.hp <= target.max_hp * target.enrage_below:
            target.enraged = True
            self._log('{} is enraged!'.format(target.name))
            self.events.append({'type': 'enrage', 'unit': target})
        if not target.alive:
            target.statuses = []
            if target.is_hero:
                target.fallen = True
            self._log('{} falls.'.format(target.name))
            self.events.append({'type': 'fall', 'unit': target})

    def _heal(self, source, target, amount, quiet=False):
        if not target.alive or amount <= 0:
            return 0
        before = target.hp
        target.hp = min(target.max_hp, target.hp + amount)
        healed = target.hp - before
        if amount > healed:            # for the battle log
            self.events.append({'type': 'overheal', 'source': source,
                                'target': target, 'amount': amount - healed})
        radiance = source.trait('overheal_shield') if source else None
        if radiance and amount > healed:
            cap = int(target.max_hp * radiance['cap'])
            current = target.shield
            add = min(amount - healed, cap - current)
            if add > 0:
                shield = target.status('shield')
                if shield:
                    shield['amount'] += add
                else:
                    target.statuses.append({'kind': 'shield', 'amount': add})
                self.events.append({'type': 'status', 'target': target,
                                    'kind': 'shield'})
        if healed:
            if not quiet:
                self._log('{} heals {} for {}.'.format(
                    source.name, target.name, healed))
            self.events.append({'type': 'heal', 'source': source,
                                'target': target, 'amount': healed,
                                'hp': target.hp})
        return healed

    def _debuff_lands(self, unit, target, eff):
        chance = eff.get('chance', 1.0) + unit.stat('ehit') - target.stat('eres')
        landed = self.rng.random() < max(DEBUFF_MIN, min(DEBUFF_MAX, chance))
        self.events.append({'type': 'debuff_roll', 'source': unit,
                            'target': target, 'landed': landed,
                            'status': eff.get('status', eff.get('type'))})
        return landed

    def _apply_debuff(self, unit, target, eff):
        kind = eff['type']
        if kind == 'dot':
            dmg = unit.stat(eff['stat']) * eff['pct']
            boost = unit.trait('dot_boost')
            if boost and boost['status'] == eff['status']:
                dmg *= 1 + boost['pct']
            st = {'kind': eff['status'], 'dmg': max(1, int(dmg)),
                  'turns': eff['turns'], 'source': unit, 'debuff': True}
            vuln = unit.trait('mark_vuln')
            if vuln and vuln['status'] == eff['status']:
                st['vuln'] = vuln['pct']
            self._add_status(target, st)
        elif kind == 'debuff':
            extend = unit.trait('debuff_extend')
            self._add_status(target, {'kind': eff['status'], 'stat': eff['stat'],
                                      'pct': eff['pct'],
                                      'turns': eff['turns'] + (
                                          extend['turns'] if extend else 0),
                                      'debuff': True})
        elif kind == 'taunt':
            self._add_status(target, {'kind': 'taunt', 'source': unit,
                                      'turns': eff['turns']})

    def _add_status(self, unit, status):
        unit.statuses = [s for s in unit.statuses if s['kind'] != status['kind']]
        if unit is self.actor and 'turns' in status:
            status['fresh'] = True     # don't tick down at the end of this turn
        unit.statuses.append(status)
        self.events.append({'type': 'status', 'target': unit,
                            'kind': status['kind']})

    # ---------------------------------------------------------- enemies
    def _enemy_choice(self, unit):
        foes = self.living(self.heroes)
        if not foes:
            return None, None
        if getattr(unit, 'smart', False):  # an arena rival hero
            from .auto import choose
            return choose(_Mirror(self), unit)
        for ability_id in unit.abilities:
            if not self.ready(unit, ability_id):
                continue
            ab = self.ability(ability_id)
            if ab['ai'] == 'summon':
                eff = ab['effects'][0]
                if len(self.living(self.enemies)) >= eff['max_enemies']:
                    continue
            target = None
            if ab['target'] == 'enemy':
                target = self._enemy_target(unit, foes)
            return ability_id, target
        return None, None

    def _telegraph(self, unit):
        """A boss whose warned ability will be ready next turn says so, so
        the party can brace (shield, taunt, heal) before it lands."""
        if not unit.alive or unit.is_hero or not unit.boss or \
                unit.has('charging'):
            return
        for a in unit.abilities:
            if unit.cooldowns.get(a, 0) > 1:
                continue
            ab = self.ability(a)
            if unit.cooldowns.get(a, 0) == 1 and ab.get('telegraph'):
                unit.statuses.append({'kind': 'charging', 'ability': a})
                text = '{} {}!'.format(unit.name, ab['telegraph'])
                self._log(text)
                self.events.append({'type': 'telegraph', 'unit': unit,
                                    'ability': ab['name'], 'text': text})
            return          # only the next ability in its order matters

    def upcoming(self, n=6):
        """The next n units to act: the rest of this round, then the next
        round by SPD (before the small random wobble)."""
        order = [u for u in self.queue if u.alive]
        nxt = sorted(self.living(self.heroes) + self.living(self.enemies),
                     key=lambda u: u.stat('spd'), reverse=True)
        while len(order) < n and nxt:
            order += nxt
        return order[:n]

    def _enemy_target(self, unit, foes):
        taunt = unit.status('taunt')
        if taunt and taunt['source'].alive:
            return taunt['source']
        if self.rng.random() < LOWEST_HP_BIAS:
            return min(foes, key=lambda h: h.hp / h.max_hp)
        return self.rng.choice(foes)

    # ---------------------------------------------------------- helpers
    def _variance(self):
        return self.rng.uniform(1 - VARIANCE, 1 + VARIANCE)

    def _log(self, text):
        self.log.append(text)
        del self.log[:-LOG_LENGTH]

    def drain_events(self):
        events, self.events = self.events, []
        return events


class _Mirror:
    """The battle seen from the enemy side, so an arena rival hero can use
    the same choices Auto makes for the player's heroes."""

    def __init__(self, battle):
        self._battle = battle
        self.heroes = battle.enemies
        self.enemies = battle.heroes

    def __getattr__(self, name):
        return getattr(self._battle, name)
