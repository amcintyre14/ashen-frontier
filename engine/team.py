"""Team Level and Stamina, mixed into the Profile (data/team.json).

The Team Level is the account's level: it caps every hero's level and
opens game modes (the Arena at 10). Team EXP comes only from Stamina spent
on campaign stages (1 EXP per Stamina) and from Team EXP rewards (daily
goals). Stamina refills over real time.
"""
import time

from .data import load


def cfg():
    return load('team')


def team_exp_to_next(level):
    c = cfg()
    return max(1, int(round(c['exp_scale'] * level ** c['exp_power'])))


class TeamMixin:
    def init_team(self, level=1):
        self.team = {'level': level, 'exp': 0, 'stamina': None,
                     'stamina_time': None, 'refills': {'date': None,
                                                       'count': 0}}
        if not hasattr(self, 'time_now'):
            self.time_now = None    # tests set a fixed time in seconds
        self.team['stamina'] = self.max_stamina()
        self.team['stamina_time'] = self.now()

    def now(self):
        return self.time_now if self.time_now is not None else time.time()

    # ------------------------------------------------------------ level
    @property
    def team_level(self):
        return self.team['level']

    def add_team_exp(self, amount, summary=None):
        """Add Team EXP; returns the Team Levels gained (each gives some
        Stamina). Noted in summary['team']."""
        c = cfg()
        gained = []
        t = self.team
        if t['level'] < c['max_level']:
            t['exp'] += amount
            while t['level'] < c['max_level'] and \
                    t['exp'] >= team_exp_to_next(t['level']):
                t['exp'] -= team_exp_to_next(t['level'])
                t['level'] += 1
                gained.append(t['level'])
            if t['level'] >= c['max_level']:
                t['exp'] = 0
        if gained:
            self.add_stamina(c['stamina']['level_up_stamina'] * len(gained))
        if summary is not None:
            info = summary.setdefault('team', {'exp': 0, 'levels': []})
            info['exp'] += amount
            info['levels'] += gained
        return gained

    def mode_open(self, mode_id):
        """True if a Team-Level game mode (e.g. 'arena') is open."""
        need = next(u['level'] for u in cfg()['unlocks'] if u['id'] == mode_id)
        return self.team_level >= need

    def next_unlock(self):
        return next((u for u in cfg()['unlocks']
                     if u['level'] > self.team_level), None)

    # ------------------------------------------------------------ stamina
    def max_stamina(self):
        s = cfg()['stamina']
        return s['max_base'] + s['max_per_level'] * self.team['level']

    def stamina(self):
        """Current Stamina, after refilling for the time that has passed."""
        t = self.team
        period = cfg()['stamina']['regen_minutes'] * 60.0
        now = self.now()
        cap = self.max_stamina()
        if t['stamina'] >= cap:
            t['stamina_time'] = now
            return t['stamina']
        ticks = int((now - t['stamina_time']) // period)
        if ticks > 0:
            t['stamina'] = min(cap, t['stamina'] + ticks)
            t['stamina_time'] += ticks * period
            if t['stamina'] >= cap:
                t['stamina_time'] = now
        return t['stamina']

    def next_stamina_in(self):
        """Seconds until the next point of Stamina (0 when full)."""
        if self.stamina() >= self.max_stamina():
            return 0
        period = cfg()['stamina']['regen_minutes'] * 60.0
        return max(0, int(period - (self.now() - self.team['stamina_time'])))

    def add_stamina(self, n):
        self.team['stamina'] = self.stamina() + n

    def spend_stamina(self, n, summary=None):
        """Spend up to n Stamina (never below 0) for Team EXP."""
        n = min(n, self.stamina())
        if n <= 0:
            return 0
        full = self.stamina() >= self.max_stamina()
        self.team['stamina'] -= n
        if full:                     # refilling starts from now
            self.team['stamina_time'] = self.now()
        self.add_team_exp(n, summary)
        return n

    def stage_cost(self, stage_id):
        from .campaign import world_of
        return cfg()['stage_cost'][world_of(stage_id)['id']]

    def can_start_stage(self, stage_id):
        return self.stamina() >= self.stage_cost(stage_id)

    def refills_left(self):
        r = self.team['refills']
        if r.get('date') != self.today():
            self.team['refills'] = r = {'date': self.today(), 'count': 0}
        return cfg()['stamina']['refill']['per_day'] - r['count']

    def can_refill(self):
        return self.refills_left() > 0 and self.can_afford(
            {'gems': cfg()['stamina']['refill']['gems']})

    def refill_stamina(self):
        if not self.can_refill():
            return False
        r = cfg()['stamina']['refill']
        self.pay({'gems': r['gems']})
        self.team['refills']['count'] += 1
        self.add_stamina(r['amount'])
        return True

    # ------------------------------------------------------------ save
    def team_to_dict(self):
        return {'team': self.team}

    def team_from_dict(self, d):
        if 'team' in d:
            self.init_team()
            self.team.update(d['team'])
        else:
            # Older saves: the team starts at your highest hero's level, so
            # no hero is above the cap, with full Stamina.
            self.init_team(max(h['level'] for h in self.heroes.values()))
