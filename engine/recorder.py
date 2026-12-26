"""Battle recorder: turns a battle's events into stats for balancing.

A BattleRecorder watches the events a Battle emits (feed it whatever
battle.drain_events() returns) and, at the end, builds a record: the
party and foes, the result, rounds and turns, and for every unit the
damage dealt and taken, healing, crits, misses, abilities used and when it
fell. Records are plain dicts (saved one JSON line each) and report_text()
turns them into a compact text report to paste to Claude.

No Pythonista imports here: the screens own the file and the clipboard.
"""
import json
import time

from .data import load
from .units import BASIC_ATTACK

MAX_RECORDS = 300        # oldest records are dropped beyond this
REPORT_HEADER = (
    'Ashen Frontier battle log. Per battle: stage, mode, result, rounds '
    '(everyone acts once per round), hero turns, Team Level, Auto. Party '
    'rows: hero, level, stars, power, ability levels. Unit rows: dealt / '
    'taken / healed done / shield absorbed / crits / misses+parried / turns '
    '/ round fallen (- = stood). HP% = HP left at the end.')


def _unit_key(unit):
    return unit.uid


class BattleRecorder:
    def __init__(self, battle, profile, stage_id, mode='campaign',
                 auto=False, speed=1, extra=None):
        self.battle = battle
        self.started = time.time()
        self.units = {}              # uid -> stats dict
        self.current = {}            # uid -> ability id being used
        self.wave_rounds = []        # round each wave started
        self.events_seen = 0
        self.meta = {
            'stage': stage_id,
            'name': battle.stage.get('name', ''),
            'mode': mode,
            'auto': bool(auto), 'speed': speed,
            'team_level': getattr(profile, 'team_level', None),
            'party': [self._hero_info(profile, u) for u in battle.heroes],
            'date': time.strftime('%Y-%m-%d %H:%M'),
        }
        if extra:
            self.meta.update(extra)
        for u in battle.heroes:
            self._unit(u)
        self.foes = []          # (wave, name, level, boss, summoned)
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
        key = _unit_key(unit)
        if key not in self.units:
            self.units[key] = {
                'name': unit.name, 'side': 'hero' if unit.is_hero else 'foe',
                'id': unit.source_id, 'level': unit.level,
                'boss': bool(getattr(unit, 'boss', False)),
                'max_hp': unit.max_hp, 'dealt': 0, 'taken': 0, 'healed': 0,
                'healed_in': 0, 'absorbed': 0, 'crits': 0, 'hits': 0,
                'misses': 0, 'parried': 0, 'dodged': 0, 'turns': 0,
                'fell_round': None, 'abilities': {}, 'ability_dmg': {},
                'statuses_on': {}}
        return self.units[key]

    def _note_wave(self):
        b = self.battle
        self.wave_rounds.append(b.round)
        for e in b.enemies:
            self._unit(e)
            self.foes.append((b.wave_index + 1, e.name, e.level,
                              bool(e.boss), False))

    # ------------------------------------------------------------ events
    def observe(self, events):
        """Take a list of battle events (as from drain_events())."""
        for ev in events:
            self.events_seen += 1
            t = ev['type']
            if t == 'turn':
                self._unit(ev['unit'])['turns'] += 1
            elif t == 'action':
                u = self._unit(ev['unit'])
                name = ev['ability']
                u['abilities'][name] = u['abilities'].get(name, 0) + 1
                self.current[_unit_key(ev['unit'])] = name
            elif t == 'damage':
                src, tgt = ev.get('source'), ev['target']
                amount = ev['amount']
                tu = self._unit(tgt)
                tu['taken'] += amount
                tu['absorbed'] += ev.get('absorbed', 0) or 0
                if src is not None:
                    su = self._unit(src)
                    su['dealt'] += amount
                    su['hits'] += 1
                    if ev.get('kind') == 'crit':
                        su['crits'] += 1
                    how = self._how(src, ev.get('kind'))
                    su['ability_dmg'][how] = su['ability_dmg'].get(how, 0) \
                        + amount
            elif t == 'heal':
                tu = self._unit(ev['target'])
                tu['healed_in'] += ev['amount']
                if ev.get('source') is not None:
                    self._unit(ev['source'])['healed'] += ev['amount']
            elif t == 'miss':
                self._unit(ev['source'])['misses'] += 1
                self._unit(ev['target'])['dodged'] += 1
            elif t == 'parry':
                self._unit(ev['unit'])['dodged'] += 1
                actor = self.battle.actor
                if actor is not None:
                    self._unit(actor)['parried'] += 1
            elif t == 'status':
                tu = self._unit(ev['target'])
                k = ev['kind']
                tu['statuses_on'][k] = tu['statuses_on'].get(k, 0) + 1
            elif t == 'fall':
                self._unit(ev['unit'])['fell_round'] = self.battle.round
            elif t == 'wave' and ev.get('index', 0) > 0:
                self._note_wave()
            elif t == 'summon':
                e = ev['unit']
                self._unit(e)
                self.foes.append((self.battle.wave_index + 1, e.name,
                                  e.level, False, True))

    def _how(self, src, kind):
        """What a hit came from: the ability being used, or a tick/counter."""
        if kind in ('burn', 'poison', 'bleed', 'dot'):
            return kind + ' ticks'
        if kind == 'counter':
            return 'counter'
        actor = self.battle.actor
        if actor is src:
            return self.current.get(_unit_key(src), 'Attack')
        return 'counter/trait'

    # ------------------------------------------------------------ result
    def finish(self, summary=None, retreated=False):
        """The finished record (a dict). summary: the rewards summary."""
        b = self.battle
        for u in b.heroes + b.enemies:
            self._unit(u)['hp_left'] = round(100.0 * max(0, u.hp) / u.max_hp)
        rec = dict(self.meta)
        rec.update({
            'result': 'retreat' if retreated else (b.result or 'unfinished'),
            'stars': b.stars,
            'rounds': b.round,
            'hero_turns': b.hero_turns,
            'waves': b.wave_index + 1, 'wave_rounds': self.wave_rounds,
            'fallen': b.fallen,
            'seconds': int(time.time() - self.started),
            'foes': self.foes,
            'units': list(self.units.values()),
        })
        if summary:
            rec['rewards'] = {k: summary[k] for k in
                              ('exp', 'wallet', 'stones', 'team', 'points',
                               'rating_change')
                              if summary.get(k)}
            rec['loot'] = len(summary.get('loot', []))
        return rec


# ---------------------------------------------------------------- files
def append_record(path, record):
    """Add a record to a JSON-lines log, keeping the newest MAX_RECORDS."""
    records = read_records(path)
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


# ---------------------------------------------------------------- report
def _row(u):
    fell = u['fell_round'] if u['fell_round'] is not None else '-'
    return '{} L{}{} | {} / {} / {} / {} | crit {} | miss {}+{} | turns {} | ' \
        'fell {} | HP {}%'.format(
            u['name'], u['level'], ' BOSS' if u['boss'] else '',
            u['dealt'], u['taken'], u['healed'], u['absorbed'], u['crits'],
            u['misses'], u['parried'], u['turns'], fell, u.get('hp_left', 0))


def group_foes(rows):
    """Add up foes of the same name and level (bosses stay on their own
    row): totals for damage and turns, the last round one fell, average HP
    left."""
    groups = {}
    order = []
    for u in rows:
        key = (u['name'], u['level'], u['boss'], u['id'] if u['boss'] else '')
        if u['boss']:
            key = key + (len(order),)
        if key not in groups:
            order.append(key)
            groups[key] = dict(u, abilities={}, ability_dmg={}, count=0,
                               hp_sum=0, dealt=0, taken=0, healed=0,
                               absorbed=0, crits=0, misses=0, parried=0,
                               turns=0, fell_round=None)
        g = groups[key]
        g['count'] += 1
        for k in ('dealt', 'taken', 'healed', 'absorbed', 'crits', 'misses',
                  'parried', 'turns'):
            g[k] += u[k]
        g['hp_sum'] += u.get('hp_left', 0)
        if u['fell_round'] is not None:
            g['fell_round'] = max(g['fell_round'] or 0, u['fell_round'])
    out = []
    for key in order:
        g = groups[key]
        if g['count'] > 1:
            g['name'] = '{}x {}'.format(g['count'], g['name'])
        g['hp_left'] = int(round(g['hp_sum'] / float(g['count'])))
        out.append(g)
    return out


def report_text(records):
    """Compact text for pasting to Claude: a header, then one block per
    battle (oldest first)."""
    lines = [REPORT_HEADER, '']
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
        lines.append('Heroes (dealt / taken / healed / absorbed):')
        for u in r['units']:
            if u['side'] == 'hero':
                lines.append('  ' + _row(u))
                top = sorted(u['ability_dmg'].items(), key=lambda kv: -kv[1])
                uses = ', '.join('{} x{}'.format(a, n) for a, n in
                                 sorted(u['abilities'].items(),
                                        key=lambda kv: -kv[1]))
                if uses:
                    lines.append('    used: ' + uses)
                if top:
                    lines.append('    dmg by: ' + ', '.join(
                        '{} {}'.format(a, d) for a, d in top[:4]))
        foes_rows = [u for u in r['units'] if u['side'] == 'foe']
        if foes_rows:
            lines.append('Foes, same kinds added up (dealt / taken / healed '
                         '/ absorbed):')
            for u in group_foes(foes_rows):
                lines.append('  ' + _row(u))
        rw = r.get('rewards')
        if rw:
            lines.append('Rewards: ' + json.dumps(rw, separators=(',', ':')))
        lines.append('')
    return '\n'.join(lines)


def overview_text(records):
    """A few lines summing up many battles: clear rate and averages per
    stage. Handy at the top of a big paste."""
    by = {}
    for r in records:
        by.setdefault((r['stage'], r['mode']), []).append(r)
    out = ['Overview ({} battles): stage mode | fights | wins | 3* | '
           'avg rounds | avg falls'.format(len(records))]
    for (stage, mode), rs in sorted(by.items()):
        wins = [r for r in rs if r['result'] == 'victory']
        out.append('{} {} | {} | {} | {} | {:.1f} | {:.1f}'.format(
            stage, mode, len(rs), len(wins),
            sum(1 for r in wins if r['stars'] == 3),
            sum(r['rounds'] for r in rs) / float(len(rs)),
            sum(r['fallen'] for r in rs) / float(len(rs))))
    return '\n'.join(out)
