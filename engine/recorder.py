"""Battle recorder: turns a battle's events into stats for balancing.

A BattleRecorder watches the events a Battle emits (feed it whatever
battle.drain_events() returns) and, at the end, builds a record (a plain
dict, saved as one JSON line). report_text() turns records into a compact
text report to paste to Claude.

What a record holds:
- setup: stage, mode, Auto and speed, Team Level, build tag, the state
  before the fight (Stamina, gold, gems, Team EXP), each hero's level,
  stars, power, gear, ability levels and real stats; foes by wave.
- outcome: result, stars, rounds, hero turns, wave start rounds; on a
  defeat the wave lost on and the HP left on the boss and the other foes.
- per unit: damage dealt (and the overkill part), taken, healing done (and
  the overheal part), shield absorbed, crits, misses, parries, turns, the
  round they fell, their lowest HP% and when, HP left; abilities used with
  damage, crits and turns the ability was ready but not used; debuffs
  landed and resisted; turns lost to Sleep; turns spent with each status.
- enemy behaviour: the share of foes' hits on each hero, and how often a
  taunted foe hit its taunter.
- boss telegraphs: whether the party braced and the damage that followed.
The game adds the attempt number on the stage and the time since the last
battle when it saves the record (add_context).

No Pythonista imports here: the screens own the file and the clipboard.
"""
import json
import time

from .data import load
from .units import BASIC_ATTACK, CORE

MAX_RECORDS = 300        # oldest records are dropped beyond this
DIRECT = ('phys', 'magic', 'crit')         # damage kinds from a hit
DOTS = ('burn', 'poison', 'bleed', 'dot')
BRACE_AI = ('guard', 'stance', 'heal_all', 'heal', 'cleanse_all')
# (a taunt is not bracing: telegraphed boss attacks hit the whole party)
STAT_KEYS = CORE + ('crit', 'eva')
SUMMED = ('dealt', 'overkill', 'taken', 'healed', 'overheal', 'absorbed',
          'crits', 'misses', 'parried', 'turns')

REPORT_HEADER = (
    'Ashen Frontier battle log ({build}). Per battle: stage | mode | result '
    '| rounds (everyone acts once a round) | hero turns | Team Level | '
    'Auto. Unit rows: dealt (overkill) / taken / healed (overheal) / shield '
    'absorbed | crits | misses+parried | turns | round fell (- = stood) | '
    'lowest HP% @round | HP% at the end | share of foe hits taken. '
    'Abilities: uses, average damage, crits, turns ready but unused. '
    'Debuffs landed/tried. Status uptime = hero turns started with it.')


def _key(unit):
    return unit.uid


class BattleRecorder:
    def __init__(self, battle, profile, stage_id, mode='campaign',
                 auto=False, speed=1, extra=None):
        from .version import build_tag
        self.battle = battle
        self.started = time.time()
        self.units = {}              # uid -> stats dict
        self.current = {}            # uid -> ability name being used
        self.ready_now = {}          # hero uid -> abilities ready this turn
        self.hp = {}                 # uid -> last known HP
        self.wave_rounds = []
        self.telegraphs = []         # boss, ability, round, braced, damage
        self.watch = {}              # boss uid -> telegraph waiting to land
        self.landing = None          # (boss uid, telegraph) hitting now
        self.foes = []               # (wave, name, level, boss, summoned)
        before = {}
        if hasattr(profile, 'stamina'):
            before = {'stamina': profile.stamina(),
                      'max_stamina': profile.max_stamina(),
                      'team_exp': profile.team['exp']}
        before.update({k: profile.wallet.get(k, 0)
                       for k in ('gold', 'gems', 'tomes')})
        self.meta = {
            'stage': stage_id,
            'name': battle.stage.get('name', ''),
            'mode': mode,
            'auto': bool(auto), 'speed': speed,
            'team_level': getattr(profile, 'team_level', None),
            'build': build_tag(),
            'before': before,
            'best_before': profile.stars.get(stage_id, 0)
            if hasattr(profile, 'stars') else None,
            'party': [self._hero_info(profile, u) for u in battle.heroes],
            'date': time.strftime('%Y-%m-%d %H:%M'),
            'ts': int(self.started),
        }
        if extra:
            self.meta.update(extra)
        for u in battle.heroes:
            self._unit(u)
        self._note_wave()

    # ------------------------------------------------------------ setup
    @staticmethod
    def _hero_info(profile, unit):
        hid = unit.source_id
        h = profile.heroes.get(hid, {})
        info = {'hero': hid, 'level': unit.level,
                'stars': profile.hero_stars(hid) if hid in profile.heroes
                else None,
                'power': profile.hero_power(hid) if hid in profile.heroes
                else None,
                'gear': len(h.get('gear', {})),
                'stats': {k: unit.base.get(k) for k in STAT_KEYS},
                'abilities': {load('abilities')[a]['name']:
                              profile.ability_level(hid, a)
                              for a in unit.abilities
                              if a in load('abilities') and
                              a != BASIC_ATTACK}}
        if info['gear']:
            items = [profile.items[i] for i in h['gear'].values()
                     if i in profile.items]
            if items:
                info['gear_level'] = round(sum(i['level'] for i in items)
                                           / float(len(items)), 1)
                info['gear_rarity'] = max(
                    (i['rarity'] for i in items),
                    key=list(load('rarities')).index)
        return info

    def _unit(self, unit):
        key = _key(unit)
        if key not in self.units:
            self.units[key] = {
                'name': unit.name, 'side': 'hero' if unit.is_hero else 'foe',
                'id': unit.source_id, 'level': unit.level,
                'boss': bool(getattr(unit, 'boss', False)),
                'max_hp': unit.max_hp, 'dealt': 0, 'overkill': 0,
                'taken': 0, 'healed': 0, 'overheal': 0, 'healed_in': 0,
                'absorbed': 0, 'crits': 0, 'hits': 0, 'misses': 0,
                'parried': 0, 'dodged': 0, 'turns': 0, 'slept': 0,
                'fell_round': None, 'min_hp': 100, 'min_hp_round': 0,
                'foe_hits': 0, 'abilities': {}, 'ability_dmg': {},
                'ability_crits': {}, 'idle': {},
                'debuffs_tried': 0, 'debuffs_landed': 0,
                'debuff_kinds': {}, 'resisted': 0,
                'statuses_on': {}, 'uptime': {},
                'taunted_attacks': 0, 'taunt_held': 0}
            self.hp[key] = unit.hp
        return self.units[key]

    def _note_wave(self):
        b = self.battle
        self.wave_rounds.append(b.round)
        for e in b.enemies:
            self._unit(e)
            self.foes.append((b.wave_index + 1, e.name, e.level,
                              bool(e.boss), False))

    def _set_hp(self, unit, hp):
        u = self._unit(unit)
        self.hp[_key(unit)] = hp
        pct = int(round(100.0 * max(0, hp) / unit.max_hp))
        if pct < u['min_hp']:
            u['min_hp'] = pct
            u['min_hp_round'] = self.battle.round

    # ------------------------------------------------------------ events
    def observe(self, events):
        """Take a list of battle events (as from drain_events())."""
        b = self.battle
        for ev in events:
            t = ev['type']
            if t == 'turn':
                unit = ev['unit']
                u = self._unit(unit)
                u['turns'] += 1
                self.landing = None
                if unit.is_hero and b.awaiting and b.actor is unit:
                    # what this hero could use now, to spot unused abilities
                    self.ready_now[_key(unit)] = [
                        a for a in unit.abilities
                        if a != BASIC_ATTACK and b.ready(unit, a)]
                    for s in unit.statuses:
                        k = s['kind']
                        u['uptime'][k] = u['uptime'].get(k, 0) + 1
            elif t == 'action':
                self._action(ev)
            elif t == 'damage':
                self._damage(ev)
            elif t == 'heal':
                tu = self._unit(ev['target'])
                tu['healed_in'] += ev['amount']
                self._set_hp(ev['target'], ev.get('hp', ev['target'].hp))
                if ev.get('source') is not None:
                    self._unit(ev['source'])['healed'] += ev['amount']
            elif t == 'overheal':
                if ev.get('source') is not None:
                    self._unit(ev['source'])['overheal'] += ev['amount']
            elif t == 'miss':
                self._unit(ev['source'])['misses'] += 1
                self._unit(ev['target'])['dodged'] += 1
            elif t == 'parry':
                self._unit(ev['unit'])['dodged'] += 1
                if b.actor is not None:
                    self._unit(b.actor)['parried'] += 1
            elif t == 'debuff_roll':
                su = self._unit(ev['source'])
                su['debuffs_tried'] += 1
                k = ev.get('status') or '?'
                tried, landed = su['debuff_kinds'].get(k, (0, 0))
                su['debuff_kinds'][k] = (tried + 1,
                                         landed + (1 if ev['landed'] else 0))
                if ev['landed']:
                    su['debuffs_landed'] += 1
                else:
                    self._unit(ev['target'])['resisted'] += 1
            elif t == 'status':
                tu = self._unit(ev['target'])
                k = ev['kind']
                tu['statuses_on'][k] = tu['statuses_on'].get(k, 0) + 1
            elif t == 'asleep':
                self._unit(ev['unit'])['slept'] += 1
            elif t == 'telegraph':
                tele = {'boss': ev['unit'].name, 'ability': ev['ability'],
                        'round': b.round, 'braced': [], 'damage': 0,
                        'landed': False}
                self.telegraphs.append(tele)
                self.watch[_key(ev['unit'])] = tele
            elif t == 'fall':
                self._unit(ev['unit'])['fell_round'] = b.round
                self._set_hp(ev['unit'], 0)
            elif t == 'wave' and ev.get('index', 0) > 0:
                self._note_wave()
            elif t == 'summon':
                e = ev['unit']
                self._unit(e)
                self.foes.append((b.wave_index + 1, e.name, e.level,
                                  False, True))

    def _action(self, ev):
        unit = ev['unit']
        u = self._unit(unit)
        name = ev['ability']
        u['abilities'][name] = u['abilities'].get(name, 0) + 1
        self.current[_key(unit)] = name
        self.landing = None
        if unit.is_hero:
            ready = self.ready_now.pop(_key(unit), [])
            for a in ready:
                if a != ev.get('ability_id'):
                    an = load('abilities')[a]['name']
                    u['idle'][an] = u['idle'].get(an, 0) + 1
            ai = load('abilities').get(ev.get('ability_id'), {}).get('ai')
            if ai in BRACE_AI:
                for tele in self.watch.values():
                    if not tele['landed']:
                        tele['braced'].append('{} {}'.format(unit.name, name))
        else:
            taunter = ev.get('taunter')
            if taunter is not None:
                tu = self._unit(taunter)
                tu['taunted_attacks'] += 1
                if taunter in (ev.get('targets') or []):
                    tu['taunt_held'] += 1
            tele = self.watch.get(_key(unit))
            if tele and not tele['landed']:
                tele['landed'] = True
                self.landing = (_key(unit), tele)
                del self.watch[_key(unit)]

    def _damage(self, ev):
        src, tgt = ev.get('source'), ev['target']
        amount = ev['amount']
        tu = self._unit(tgt)
        absorbed = ev.get('absorbed', 0) or 0
        before = self.hp.get(_key(tgt), tgt.max_hp)
        hp_after = ev.get('hp', tgt.hp)
        over = max(0, (amount - absorbed) - before) if hp_after <= 0 else 0
        tu['taken'] += amount
        tu['absorbed'] += absorbed
        self._set_hp(tgt, hp_after)
        if src is None:
            return
        su = self._unit(src)
        su['dealt'] += amount
        su['overkill'] += over
        su['hits'] += 1
        kind = ev.get('kind')
        how = self._how(src, kind)
        su['ability_dmg'][how] = su['ability_dmg'].get(how, 0) + amount
        if kind == 'crit':
            su['crits'] += 1
            su['ability_crits'][how] = su['ability_crits'].get(how, 0) + 1
        if not src.is_hero and tgt.is_hero and kind in DIRECT:
            tu['foe_hits'] += 1
        if self.landing and self.landing[0] == _key(src):
            self.landing[1]['damage'] += amount

    def _how(self, src, kind):
        """What a hit came from: the ability being used, or a tick/counter."""
        if kind in DOTS:
            return kind + ' ticks'
        if kind == 'counter':
            return 'counter'
        if self.battle.actor is src:
            return self.current.get(_key(src), 'Attack')
        return 'counter/trait'

    # ------------------------------------------------------------ result
    def finish(self, summary=None, retreated=False):
        """The finished record (a dict). summary: the rewards summary."""
        b = self.battle
        for u in b.heroes + b.enemies:
            self._unit(u)['hp_left'] = round(100.0 * max(0, u.hp) / u.max_hp)
        hero_rows = [u for u in self.units.values() if u['side'] == 'hero']
        foe_hits = sum(u['foe_hits'] for u in hero_rows) or 1
        for u in hero_rows:
            u['foe_hit_share'] = int(round(100.0 * u['foe_hits'] / foe_hits))
        rec = dict(self.meta)
        result = 'retreat' if retreated else (b.result or 'unfinished')
        rec.update({
            'result': result,
            'stars': b.stars,
            'rounds': b.round,
            'hero_turns': b.hero_turns,
            'waves': b.wave_index + 1, 'wave_rounds': self.wave_rounds,
            'fallen': b.fallen,
            'seconds': int(time.time() - self.started),
            'foes': self.foes,
            'units': list(self.units.values()),
            'telegraphs': self.telegraphs,
        })
        standing = [u for u in hero_rows if u['fell_round'] is None]
        if standing:             # the lowest any surviving hero got
            lowest = min(standing, key=lambda u: u['min_hp'])
            rec['closest'] = {'hero': lowest['name'],
                              'hp': lowest['min_hp'],
                              'round': lowest['min_hp_round']}
        if result != 'victory':
            left = [e for e in b.enemies if e.alive]
            rec['lost'] = {
                'wave': b.wave_index + 1, 'round': b.round,
                'foes_left': len(left),
                'boss_hp': next((round(100.0 * e.hp / e.max_hp)
                                 for e in left if e.boss), None),
                'foe_hp': int(round(100.0 * sum(e.hp for e in left) /
                                    max(1, sum(e.max_hp for e in left))))
                if left else 0}
        if summary:
            rec['rewards'] = {k: summary[k] for k in
                              ('exp', 'wallet', 'stones', 'team', 'points',
                               'rating_change')
                              if summary.get(k)}
            rec['loot'] = len(summary.get('loot', []))
        return rec


# ---------------------------------------------------------------- files
def append_record(path, record):
    """Add a record to a JSON-lines log, keeping the newest MAX_RECORDS.
    Fills in the attempt number and time since the last battle first."""
    records = read_records(path)
    add_context(record, records)
    records.append(record)
    records = records[-MAX_RECORDS:]
    with open(path, 'w') as f:
        for r in records:
            f.write(json.dumps(r, separators=(',', ':')) + '\n')


def read_records(path):
    try:
        with open(path) as f:
            return [json.loads(line) for line in f if line.strip()]
    except (IOError, OSError, ValueError):
        return []


def add_context(record, earlier):
    """Fill in the attempt number on this stage and the minutes since the
    last battle, from the records saved before it."""
    same = [r for r in earlier if r.get('stage') == record.get('stage')
            and r.get('mode') == record.get('mode')]
    record['attempt'] = len(same) + 1
    if earlier and earlier[-1].get('ts') and record.get('ts'):
        record['since_last_min'] = max(
            0, int(round((record['ts'] - earlier[-1]['ts']) / 60.0)))
    return record


# ---------------------------------------------------------------- report
def _row(u, hero=False):
    fell = u['fell_round'] if u['fell_round'] is not None else '-'
    text = '{} L{}{} | {} ({}) / {} / {} ({}) / {} | crit {} | miss {}+{} | ' \
        'turns {} | fell {}'.format(
            u['name'], u['level'], ' BOSS' if u['boss'] else '',
            u['dealt'], u.get('overkill', 0), u['taken'], u['healed'],
            u.get('overheal', 0), u['absorbed'], u['crits'], u['misses'],
            u['parried'], u['turns'], fell)
    if (hero or u['boss']) and u['fell_round'] is None:
        text += ' | low {}% @r{}'.format(u.get('min_hp', '?'),
                                         u.get('min_hp_round', '?'))
    text += ' | HP {}%'.format(u.get('hp_left', 0))
    if hero:
        text += ' | foe hits {}%'.format(u.get('foe_hit_share', 0))
    return text


def _hero_detail(u, info):
    """Extra lines under a hero row: stats, abilities, debuffs, statuses,
    taunt."""
    out = []
    if info and info.get('stats'):
        s = info['stats']
        out.append('stats: HP {} ATK {} MAG {} DEF {} RES {} SPD {} crit '
                   '{:.0f}% eva {:.0f}%'.format(
                       s.get('hp'), s.get('atk'), s.get('mag'), s.get('def'),
                       s.get('res'), s.get('spd'),
                       100 * (s.get('crit') or 0), 100 * (s.get('eva') or 0)))
    parts = []
    for name, n in sorted(u['abilities'].items(), key=lambda kv: -kv[1]):
        dmg = u['ability_dmg'].get(name, 0)
        bit = '{} x{}'.format(name, n)
        if dmg:
            bit += ' avg {}'.format(int(round(dmg / float(n))))
        crits = u.get('ability_crits', {}).get(name)
        if crits:
            bit += ' crit {}'.format(crits)
        idle = u.get('idle', {}).get(name)
        if idle:
            bit += ' idle {}'.format(idle)
        parts.append(bit)
    for name, idle in u.get('idle', {}).items():
        if name not in u['abilities']:
            parts.append('{} x0 idle {}'.format(name, idle))
    if parts:
        out.append('abilities: ' + '; '.join(parts))
    other = {k: d for k, d in u['ability_dmg'].items()
             if k not in u['abilities']}
    if other:
        out.append('other dmg: ' + ', '.join('{} {}'.format(k, d)
                                             for k, d in other.items()))
    bits = []
    if u.get('debuffs_tried'):
        bits.append('debuffs landed {}/{} ({})'.format(
            u['debuffs_landed'], u['debuffs_tried'], ', '.join(
                '{} {}/{}'.format(k, v[1], v[0])
                for k, v in u['debuff_kinds'].items())))
    if u.get('resisted'):
        bits.append('resisted {}'.format(u['resisted']))
    if u.get('slept'):
        bits.append('turns lost asleep {}'.format(u['slept']))
    if u.get('uptime'):
        bits.append('uptime ' + ', '.join(
            '{} {}'.format(k.upper(), n) for k, n in
            sorted(u['uptime'].items(), key=lambda kv: -kv[1])))
    if u.get('taunted_attacks'):
        bits.append('taunted foes hit this hero {}/{}'.format(
            u['taunt_held'], u['taunted_attacks']))
    if bits:
        out.append(' | '.join(bits))
    return out


def group_foes(rows):
    """Add up foes of the same name and level (bosses stay on their own
    row): totals for damage and turns, the last round one fell, the lowest
    HP% any reached, average HP left."""
    groups = {}
    order = []
    for u in rows:
        key = (u['name'], u['level'], u['boss'])
        if u['boss']:
            key = key + (len(order),)
        if key not in groups:
            order.append(key)
            groups[key] = dict(u, count=0, hp_sum=0, fell_round=None,
                               min_hp=100, min_hp_round=0,
                               **{k: 0 for k in SUMMED})
        g = groups[key]
        g['count'] += 1
        for k in SUMMED:
            g[k] += u.get(k, 0)
        g['hp_sum'] += u.get('hp_left', 0)
        if u['fell_round'] is not None:
            g['fell_round'] = max(g['fell_round'] or 0, u['fell_round'])
        if u.get('min_hp', 100) < g['min_hp']:
            g['min_hp'], g['min_hp_round'] = u['min_hp'], u['min_hp_round']
    out = []
    for key in order:
        g = groups[key]
        if g['count'] > 1:
            g['name'] = '{}x {}'.format(g['count'], g['name'])
        g['hp_left'] = int(round(g['hp_sum'] / float(g['count'])))
        out.append(g)
    return out


def _context(r):
    ctx = []
    if r.get('attempt'):
        ctx.append('attempt {}'.format(r['attempt']))
    if r.get('best_before') is not None and r.get('mode') == 'campaign':
        ctx.append('best before {}*'.format(r['best_before'])
                   if r['best_before'] else 'never cleared before')
    b = r.get('before') or {}
    if b:
        ctx.append('before: stamina {}/{} gold {} gems {} Team EXP {}'.format(
            b.get('stamina', '?'), b.get('max_stamina', '?'),
            b.get('gold', '?'), b.get('gems', '?'), b.get('team_exp', '?')))
    if r.get('since_last_min') is not None:
        ctx.append('{} min since last battle'.format(r['since_last_min']))
    if r.get('build'):
        ctx.append(r['build'])
    return ctx


def report_text(records):
    """Compact text for pasting to Claude: a header, then one block per
    battle (oldest first)."""
    build = records[-1].get('build', '?') if records else '?'
    lines = [REPORT_HEADER.format(build=build), '']
    for r in records:
        stars = '{}*'.format(r['stars']) if r['result'] == 'victory' else ''
        head = '## {} {} | {} | {} {} | rounds {} | hero turns {} | ' \
            'Team Lv {} | {}{}'.format(
                r['stage'], r.get('name', ''), r['mode'],
                r['result'].upper(), stars, r['rounds'], r['hero_turns'],
                r.get('team_level'), 'Auto' if r.get('auto') else 'manual',
                ' x{}'.format(r['speed']) if r.get('speed', 1) > 1 else '')
        if r.get('rival'):
            head += ' | vs {} ({})'.format(r['rival'], r.get('difficulty'))
        lines.append(head)
        ctx = _context(r)
        if ctx:
            lines.append('Context: ' + ' | '.join(ctx))
        party = []
        for p in r['party']:
            bit = '{} L{} {}* P{}'.format(p['hero'], p['level'],
                                          p.get('stars') or '?',
                                          p.get('power') or '?')
            if p.get('gear'):
                bit += ' gear {}/7 L{} {}'.format(p['gear'],
                                                 p.get('gear_level', '?'),
                                                 p.get('gear_rarity', ''))
            ups = ['{}{}'.format(a, lv) for a, lv in p['abilities'].items()
                   if lv > 1]
            if ups:
                bit += ' abil+ ' + ','.join(ups)
            party.append(bit)
        lines.append('Party: ' + '; '.join(party))
        foes = {}
        for wave, name, level, boss, summoned in r['foes']:
            key = (wave, summoned, name, level, boss)
            foes[key] = foes.get(key, 0) + 1
        waves = {}
        for (wave, summoned, name, level, boss), n in sorted(foes.items()):
            waves.setdefault(wave, []).append('{}{}{} L{}{}'.format(
                '+' if summoned else '', '{}x '.format(n) if n > 1 else '',
                name, level, ' (boss)' if boss else '') +
                (' summoned' if summoned else ''))
        lines.append('Foes: ' + ' | '.join('w{}: {}'.format(w, ', '.join(f))
                                           for w, f in sorted(waves.items())))
        if len(r.get('wave_rounds', [])) > 1:
            lines.append('Wave start rounds: ' + ', '.join(
                str(x) for x in r['wave_rounds']))
        c = r.get('closest')
        if c:
            lines.append('Closest call: {} at {}% HP in round {}'.format(
                c['hero'], c['hp'], c['round']))
        lost = r.get('lost')
        if lost:
            text = 'Lost on wave {} round {}: {} foe{} left at {}% HP'.format(
                lost['wave'], lost['round'], lost['foes_left'],
                '' if lost['foes_left'] == 1 else 's', lost['foe_hp'])
            if lost.get('boss_hp') is not None:
                text += ', boss at {}%'.format(lost['boss_hp'])
            lines.append(text)
        for tele in r.get('telegraphs', []):
            lines.append('Telegraph r{}: {} {} -> {}, {}'.format(
                tele['round'], tele['boss'], tele['ability'],
                'braced by ' + ', '.join(tele['braced']) if tele['braced']
                else 'not braced',
                '{} damage'.format(tele['damage']) if tele['landed']
                else 'never landed'))
        info = {p['hero']: p for p in r['party']}
        lines.append('Heroes:')
        for u in r['units']:
            if u['side'] == 'hero':
                lines.append('  ' + _row(u, hero=True))
                for extra in _hero_detail(u, info.get(u['id'])):
                    lines.append('    ' + extra)
        foes_rows = [u for u in r['units'] if u['side'] == 'foe']
        if foes_rows:
            lines.append('Foes (same kinds added up):')
            for u in group_foes(foes_rows):
                lines.append('  ' + _row(u))
                if u['boss'] or u['id'] in load('heroes'):
                    uses = ', '.join('{} x{}'.format(a, n) for a, n in
                                     sorted(u['abilities'].items(),
                                            key=lambda kv: -kv[1]))
                    if uses:
                        lines.append('    used: ' + uses)
        rw = r.get('rewards')
        if rw:
            lines.append('Rewards: ' + json.dumps(rw, separators=(',', ':')))
        lines.append('')
    return '\n'.join(lines)


def overview_text(records):
    """A few lines summing up many battles per stage: fights, wins, 3
    stars, average rounds and falls, the average lowest hero HP% (how close
    the fights were), and each hero's share of foe hits."""
    by = {}
    for r in records:
        by.setdefault((r['stage'], r['mode']), []).append(r)
    out = ['Overview ({} battles): stage mode | fights | wins | 3* | '
           'avg rounds | avg falls | avg closest HP% | foe hits by hero'
           .format(len(records))]
    for (stage, mode), rs in sorted(by.items()):
        wins = [r for r in rs if r['result'] == 'victory']
        closest = [r['closest']['hp'] for r in rs if r.get('closest')]
        share = {}
        for r in rs:
            for u in r['units']:
                if u['side'] == 'hero':
                    share.setdefault(u['name'], []).append(
                        u.get('foe_hit_share', 0))
        out.append('{} {} | {} | {} | {} | {:.1f} | {:.1f} | {} | {}'.format(
            stage, mode, len(rs), len(wins),
            sum(1 for r in wins if r['stars'] == 3),
            sum(r['rounds'] for r in rs) / float(len(rs)),
            sum(r['fallen'] for r in rs) / float(len(rs)),
            int(round(sum(closest) / float(len(closest)))) if closest
            else '?',
            ', '.join('{} {}%'.format(n, int(round(sum(v) / float(len(v)))))
                      for n, v in share.items())))
    return '\n'.join(out)
