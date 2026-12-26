"""Team power, sweeps, the shop, daily goals and the login track, mixed into
the Profile (data/hub.json)."""
import datetime
import random

from . import gear as G
from .data import load
from .units import hero_stats

CORE_MAIN = ('atk', 'mag')


def cfg():
    return load('hub')


def stat_power(stats):
    w = cfg()['power']['weights']
    total = w['main'] * max(stats[s] for s in CORE_MAIN)
    for k, v in w.items():
        if k != 'main':
            total += v * stats.get(k, 0)
    return total


def base_power(hero_id, level=1):
    """Power of a hero with no gear, promotions or ability levels (for
    heroes you don't have yet)."""
    return int(round(stat_power(hero_stats(hero_id, level))))


def expected_gear(hero_id, level, rarity):
    """A full set of a rarity at a level with average main stats and no
    bonus stats: what the stage's recommended power assumes."""
    if not rarity:
        return ()
    mult = load('rarities')[rarity]['gear_mult']
    out = []
    for slot in G.slot_order():
        main = load('gear')['slots'][slot]['main'][0]
        value = G.round_stat(main, G.stat_unit(main, level) * mult)
        out.append({'slot': slot, 'kind': G.class_weapon(hero_id),
                    'rarity': rarity, 'level': level, 'name': '',
                    'main': [main, value], 'bonus': []})
    return out


def recommended_power(stage_id):
    from .campaign import stage, world_of
    st = stage(stage_id)
    world = world_of(stage_id)['id']
    c = cfg()['power']
    size = c['expected_party'].get(stage_id, c['expected_party'].get(world, 4))
    gear = c['assumed_gear'].get(world)
    starters = [h for h, d in load('heroes').items() if d.get('starter')]
    each = sum(stat_power(hero_stats(h, st['level'],
                                     expected_gear(h, st['level'], gear)))
               for h in starters) / len(starters)
    return int(round(size * each * cfg()['power']['scale']))


class HubMixin:
    def init_hub(self):
        self.daily = {}             # today's counters, goals claimed, sweeps
        self.login = {'day': 0, 'date': None, 'claimed': False}
        self.shop_log = {'date': None, 'bought': []}
        self.bag_extra = 0
        self.tips = []              # one-time tips already shown
        self.clock = None           # tests set a fixed 'YYYY-MM-DD'

    # ------------------------------------------------------------ dates
    def today(self):
        return self.clock or datetime.date.today().isoformat()

    def new_day(self):
        """Start today's counters and advance the login track, once a day."""
        d = self.today()
        if self.daily.get('date') == d:
            return False
        self.daily = {'date': d, 'counts': {}, 'claimed': [], 'sweeps': 0,
                      'all_done': False}
        if self.login.get('date') != d:
            self.login = {'day': self.login.get('day', 0) % 7 + 1, 'date': d,
                          'claimed': False}
        return True

    def count(self, key, n=1):
        self.new_day()
        counts = self.daily['counts']
        counts[key] = counts.get(key, 0) + n

    # ------------------------------------------------------------ power
    def hero_power(self, hero_id):
        h = self.heroes[hero_id]
        stats = hero_stats(hero_id, h['level'], self.gear_of(hero_id),
                           self.rank(hero_id))
        extra = sum(v - 1 for v in h.get('ability_levels', {}).values())
        weight = cfg()['power']['ability_level_weight']
        return int(round(stat_power(stats) * (1 + weight * extra)))

    def party_power(self):
        return sum(self.hero_power(h) for h in self.party)

    def power_check(self, stage_id):
        """(party power, recommended power, 'good' | 'close' | 'low')."""
        c = cfg()['power']
        have, need = self.party_power(), recommended_power(stage_id)
        ratio = have / float(need)
        verdict = ('good' if ratio >= c['good'] else
                   'close' if ratio >= c['close'] else 'low')
        return have, need, verdict

    # ------------------------------------------------------------ sweep
    def sweeps_left(self):
        self.new_day()
        return max(0, cfg()['sweep']['free_per_day'] - self.daily['sweeps'])

    def sweep_cost(self):
        return {} if self.sweeps_left() else {'gems': cfg()['sweep']['gem_cost']}

    def can_sweep(self, stage_id):
        return self.stars.get(stage_id, 0) >= 3 and \
            self.can_afford(self.sweep_cost()) and \
            self.can_start_stage(stage_id)

    def sweep(self, stage_id, rng=None):
        """Clear a 3-star stage instantly for its win rewards: EXP, gold,
        a loot roll, soul stones and the chance of a tome. Returns the same
        summary a battle gives, or None."""
        from .campaign import stage
        if not self.can_sweep(stage_id):
            return None
        self.pay(self.sweep_cost())
        self.daily['sweeps'] += 1
        rng = rng or random.Random()
        st = stage(stage_id)
        summary = {'result': 'victory', 'stars': 3, 'fallen': 0,
                   'exp': st['exp'], 'levels': [], 'first_clear': False,
                   'new_best': False, 'recruit': None, 'joined': None,
                   'loot': [], 'bag_full': 0, 'wallet': {}, 'star_gold': 0,
                   'swept': True}
        self.spend_stamina(self.stage_cost(stage_id), summary)
        self.battle_rewards(st, summary, 3, rng)
        self.give_loot(st, summary, rng)
        self.give_exp(st, summary)
        self.count('sweeps')
        self.count('wins')
        if st.get('boss'):
            self.count('boss_wins')
        return summary

    # ------------------------------------------------------------ bag
    def bag_limit(self):
        return cfg()['bag_base'] + self.bag_extra

    # ------------------------------------------------------------ shop
    def shop_offers(self):
        """Today's offers (the same all day), then the permanent ones."""
        c = cfg()['shop']
        rng = random.Random('shop-' + self.today())
        daily = rng.sample(c['pool'], min(c['daily_offers'], len(c['pool'])))
        return daily + self.stone_offers(rng) + c['permanent']

    def stone_offers(self, rng):
        """Today's soul stone offers: a few of your heroes, one each."""
        from .data import load
        c = cfg()['shop']
        heroes = load('heroes')
        owned = sorted(self.heroes)
        n = c['stones_per_purchase']
        out = []
        for hid in rng.sample(owned, min(c['stone_offers'], len(owned))):
            name = heroes[hid]['name'].split()[0]
            out.append({'id': 'stone_' + hid, 'stone_hero': hid,
                        'name': '{} {} soul stone{}'.format(
                            n, name, '' if n == 1 else 's'),
                        'give': {'stones': n},
                        'cost': dict(c['stone_prices'][heroes[hid]['rarity']])})
        return out

    def bought_today(self, offer_id):
        if self.shop_log.get('date') != self.today():
            self.shop_log = {'date': self.today(), 'bought': []}
        return offer_id in self.shop_log['bought']

    def offer_state(self, offer):
        """'ok', 'sold' (bought today), 'max' or 'poor'."""
        if offer.get('bag'):
            if self.bag_extra >= offer['max_bag_extra']:
                return 'max'
        elif self.bought_today(offer['id']):
            return 'sold'
        return 'ok' if self.can_afford(offer['cost']) else 'poor'

    def buy(self, offer_id, hero_id=None, rng=None):
        """Buy an offer. Gear and soul stone offers need hero_id (the
        weapon's kind, or whose stones they are).
        Returns {'wallet': {...}, 'items': [ids]} or None."""
        offer = next((o for o in self.shop_offers() if o['id'] == offer_id),
                     None)
        if not offer or self.offer_state(offer) != 'ok':
            return None
        hero_id = offer.get('stone_hero', hero_id)
        if self.needs_hero(offer.get('give', offer)) or \
                self.needs_hero(offer):
            if hero_id not in self.heroes:
                return None
        self.pay(offer['cost'])
        out = {'wallet': {}, 'items': []}
        rng = rng or random.Random()
        if offer.get('give'):
            self.give(offer['give'], out['wallet'], hero_id)
        if offer.get('bag'):
            self.bag_extra += offer['bag']
        level = max(h['level'] for h in self.heroes.values())
        if offer.get('set'):
            for slot in G.slot_order():
                out['items'].append(self.new_item(slot, offer['set'], level,
                                                  rng, hero_id))
        elif offer.get('item'):
            slot = rng.choice(G.slot_order())
            out['items'].append(self.new_item(slot, offer['item'], level,
                                              rng, hero_id))
        if not offer.get('bag'):
            self.shop_log['bought'].append(offer['id'])
        return out

    def new_item(self, slot, rarity, level, rng, hero_id):
        item = G.make_item(self.next_item_id, slot, rarity, level, rng,
                           G.class_weapon(hero_id))
        self.next_item_id += 1
        self.items[item['id']] = item
        return item['id']

    # ------------------------------------------------------------ daily
    def todays_goals(self):
        """[(goal, progress, claimed)] for today's three goals."""
        self.new_day()
        c = cfg()['daily']
        rng = random.Random('goals-' + self.today())
        goals = rng.sample(c['pool'], c['goals_per_day'])
        counts = self.daily['counts']
        return [(g_, min(g_['count'], counts.get(g_['key'], 0)),
                 g_['id'] in self.daily['claimed']) for g_ in goals]

    def claim_goal(self, goal_id):
        for g_, done, claimed in self.todays_goals():
            if g_['id'] == goal_id and done >= g_['count'] and not claimed:
                self.daily['claimed'].append(goal_id)
                self.add_team_exp(load('team')['goal_exp'])
                return dict(self.give({'gems': g_['gems']}),
                            team_exp=load('team')['goal_exp'])
        return None

    def all_done_ready(self):
        goals = self.todays_goals()
        return all(c for _, _, c in goals) and not self.daily['all_done']

    def claim_all_done(self):
        if not self.all_done_ready():
            return None
        self.daily['all_done'] = True
        self.add_team_exp(load('team')['all_done_exp'])
        return dict(self.give(cfg()['daily']['all_done']),
                    team_exp=load('team')['all_done_exp'])

    def login_reward(self):
        self.new_day()
        return cfg()['login'][self.login['day'] - 1]

    def claim_login(self, hero_id=None):
        """Today's login reward. One with soul stones needs hero_id."""
        self.new_day()
        reward = self.login_reward()
        if self.login['claimed'] or (reward.get('stones') and
                                     hero_id not in self.heroes):
            return None
        self.login['claimed'] = True
        return self.give(reward, hero=hero_id)

    def daily_ready(self):
        """How many daily rewards wait to be claimed (goals, bonus, login)."""
        n = sum(1 for g_, done, c in self.todays_goals()
                if done >= g_['count'] and not c)
        n += 1 if self.all_done_ready() else 0
        n += 0 if self.login['claimed'] else 1
        return n

    # ------------------------------------------------------------ tips
    def tip_seen(self, tip_id):
        if tip_id in self.tips:
            return True
        self.tips.append(tip_id)
        return False

    # ------------------------------------------------------------ save
    def hub_to_dict(self):
        return {'daily': self.daily, 'login': self.login,
                'shop_log': self.shop_log, 'bag_extra': self.bag_extra,
                'tips': self.tips}

    def hub_from_dict(self, d):
        self.init_hub()
        self.daily = dict(d.get('daily', {}))
        self.login = dict(d.get('login', self.login))
        self.shop_log = dict(d.get('shop_log', self.shop_log))
        self.bag_extra = int(d.get('bag_extra', 0))
        self.tips = list(d.get('tips', []))
