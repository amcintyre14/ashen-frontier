"""Currencies, star rewards and upgrades, mixed into the Profile.

Currencies: gold, gems and ability tomes (data/rewards.json), plus soul
stones, which belong to one hero each (self.stones). Stars pay out three
ways: gold for every new star on a stage, a bundle for the first 3 stars on
a boss stage, and milestone chests per world at 9, 18 and 27 stars. Gold and
tomes level abilities; a hero's own soul stones and gold promote them from
1 star up to 5; gold enhances gear.
"""
import random

from . import gear as G
from .data import load
from .units import unlocked_abilities, playable

OLD_RANK_CRYSTALS = (3, 6, 10, 15, 20)   # what ranks 1-5 cost before stones
CURRENCIES = ('gold', 'gems', 'tomes', 'arena')   # arena = Arena Points


def cfg():
    return load('rewards')


def world_stages(world_id):
    return next(w for w in load('campaign')['worlds']
                if w['id'] == world_id)['stages']


class EconomyMixin:
    # ------------------------------------------------------------ wallet
    def init_wallet(self):
        self.wallet = {c: 0 for c in CURRENCIES}
        self.paid_stars = {}        # stage id -> stars already paid in gold
        self.claimed = []           # milestone keys, e.g. 'w1:18'
        self.stones = {}            # hero id -> soul stones

    def needs_hero(self, bundle):
        """A reward with soul stones (or a gear set) needs a hero picked."""
        return bool(bundle.get('stones') or bundle.get('chest') or
                    bundle.get('set') or bundle.get('item'))

    def can_afford(self, cost):
        return all(self.wallet.get(k, 0) >= v for k, v in cost.items())

    def pay(self, cost):
        if not self.can_afford(cost):
            return False
        for k, v in cost.items():
            self.wallet[k] -= v
        return True

    def give(self, bundle, into=None, hero=None):
        """Add currencies from a reward dict; returns what was added. Soul
        stones in the bundle go to hero."""
        got = {}
        for k in CURRENCIES:
            if bundle.get(k):
                self.wallet[k] += bundle[k]
                got[k] = bundle[k]
        if bundle.get('stones') and hero:
            self.give_stones(hero, bundle['stones'])
            got['stones'] = bundle['stones']
        if into is not None:
            for k, v in got.items():
                into[k] = into.get(k, 0) + v
        return got

    def give_stones(self, hero_id, n, summary=None):
        """Add n soul stones for a hero; noted in summary['stones']."""
        self.stones[hero_id] = self.stones.get(hero_id, 0) + n
        if summary is not None:
            got = summary.setdefault('stones', {})
            got[hero_id] = got.get(hero_id, 0) + n

    def stone_heroes(self, stage_id):
        """The hero whose soul stones a (boss) stage drops, as a list with
        one hero id or none. Roles follow your own story: your recruits,
        your starter, the starter you recruited."""
        from .campaign import starters, story_recruits
        role = cfg()['soul_stones']['boss_heroes'].get(stage_id)
        if role is None:
            return []
        recruits = story_recruits(self.starter)
        if role == 'starter':
            hid = self.starter
        elif role.startswith('recruit_'):
            n = int(role.split('_')[1]) - 1
            hid = recruits[n] if n < len(recruits) else None
        elif role == 'recruited':
            hid = next((h for h in starters() if h in self.heroes
                        and h != self.starter), None)
        else:
            hid = role
        return [hid] if hid else []

    def drop_stones(self, st, summary, rng):
        """A win's soul stone drop: maybe one stone, only on boss stages,
        and only for a hero you have."""
        c = cfg()['soul_stones']
        for hid in self.stone_heroes(st['id']):
            if hid in self.heroes and rng.random() < self.stone_chance(hid):
                self.give_stones(hid, c['drop_amount'], summary)

    def stone_chance(self, hero_id):
        """Chance a boss win drops this hero's stone: rarer, smaller."""
        rarity = load('heroes')[hero_id]['rarity']
        return cfg()['soul_stones']['drop_chance'][rarity]

    # ------------------------------------------------------------ stars
    def settle_star_gold(self, into=None):
        """Pay gold for every star earned but not yet paid for (new stars
        after a battle, or stars from before this reward existed)."""
        from .campaign import stage
        total = 0
        for sid, stars in self.stars.items():
            new = stars - self.paid_stars.get(sid, 0)
            if new > 0:
                total += new * cfg()['star_gold_per_level'] * stage(sid)['level']
                self.paid_stars[sid] = stars
        if total:
            self.give({'gold': total}, into)
        return total

    def battle_rewards(self, st, summary, best_before, rng):
        """Currencies for a victory: win gold, star gold, the boss bundle
        random tome drops and soul stones. Recorded in summary["wallet"]
        and summary["stones"]."""
        r = cfg()
        got = summary.setdefault('wallet', {})
        self.give({'gold': r['win_gold_per_level'] * st['level']}, got)
        star_gold = self.settle_star_gold(got)
        summary['star_gold'] = star_gold
        if st.get('boss') and best_before < 3 and summary['stars'] == 3:
            self.give(r['boss_first_three_stars'], got)
        mult = r['boss_drop_mult'] if st.get('boss') else 1
        for k, chance in r['drop_chances'].items():
            if rng.random() < chance * mult:
                self.give({k: 1}, got)
        self.drop_stones(st, summary, rng)

    def milestones(self, world_id):
        """[(key, reward, reached, claimed)] for a world's star chests."""
        stars = self.total_stars(world_id)
        out = []
        for m in cfg()['milestones'].get(world_id, []):
            key = '{}:{}'.format(world_id, m['stars'])
            out.append((key, m, stars >= m['stars'], key in self.claimed))
        return out

    def claimable(self, world_id=None):
        worlds = ([world_id] if world_id else
                  [w['id'] for w in load('campaign')['worlds']])
        return sum(1 for w in worlds for _, _, ok, done in self.milestones(w)
                   if ok and not done)

    def claim(self, key, set_for=None, rng=None):
        """Claim a reached milestone. A chest with gear or soul stones needs
        set_for: the hero who gets the stones and whose weapon kind the
        set's weapon will be. Returns
        {'wallet': {...}, 'items': [ids]} or None."""
        import random
        world_id = key.split(':')[0]
        for k, m, ok, done in self.milestones(world_id):
            if k != key:
                continue
            if not ok or done:
                return None
            if self.needs_hero(m) and set_for not in self.heroes:
                return None
            out = {'wallet': {}, 'items': []}
            self.give(m, out['wallet'], set_for)
            if m.get('chest'):
                out['items'] = self.gear_set(m['chest'], world_id, set_for,
                                             rng or random.Random())
            self.claimed.append(key)
            return out
        return None

    def chest_level(self, world_id):
        levels = [s['level'] for s in world_stages(world_id)]
        top = max(h['level'] for h in self.heroes.values())
        return max(min(levels), min(max(levels), top))

    def gear_set(self, rarity, world_id, hero_id, rng):
        """A full set, one item per slot, added to the bag (even if full)."""
        level = self.chest_level(world_id)
        return [self.new_item(slot, rarity, level, rng, hero_id)
                for slot in G.slot_order()]

    # ------------------------------------------------------------ upgrades
    def ability_level(self, hero_id, ability_id):
        return self.heroes[hero_id].get('ability_levels', {}).get(ability_id, 1)

    def upgradable_abilities(self, hero_id):
        h = self.heroes[hero_id]
        return [a for a in unlocked_abilities(hero_id, h['level'])
                if playable(a)]

    def ability_cost(self, hero_id, ability_id):
        """Cost of the next level, or None at the max."""
        c = cfg()['ability_levels']
        lv = self.ability_level(hero_id, ability_id)
        return dict(c['costs'][lv - 1]) if lv < c['max'] else None

    def level_ability(self, hero_id, ability_id):
        if ability_id not in self.upgradable_abilities(hero_id):
            return False
        cost = self.ability_cost(hero_id, ability_id)
        if cost is None or not self.pay(cost):
            return False
        levels = self.heroes[hero_id].setdefault('ability_levels', {})
        levels[ability_id] = self.ability_level(hero_id, ability_id) + 1
        self.count('upgrades')
        return True

    def rank(self, hero_id):
        """Promotions so far: the hero has start_stars + rank stars."""
        return self.heroes[hero_id].get('rank', 0)

    def start_stars(self, hero_id):
        rarity = load('heroes')[hero_id]['rarity']
        return cfg()['ascension']['start_stars'][rarity]

    def hero_stars(self, hero_id):
        return self.start_stars(hero_id) + self.rank(hero_id)

    def stones_of(self, hero_id):
        return self.stones.get(hero_id, 0)

    def ascend_cost(self, hero_id):
        """{'stones': n, 'gold': g} for the next star, or None at 5 stars."""
        c = cfg()['ascension']
        stars = self.hero_stars(hero_id)
        return dict(c['costs'][stars - 1]) if stars < c['max_stars'] else None

    def can_ascend(self, hero_id):
        cost = self.ascend_cost(hero_id)
        return bool(cost) and self.stones_of(hero_id) >= cost['stones'] and \
            self.can_afford({'gold': cost['gold']})

    def ascend(self, hero_id):
        if not self.can_ascend(hero_id):
            return False
        cost = self.ascend_cost(hero_id)
        self.pay({'gold': cost['gold']})
        self.stones[hero_id] -= cost['stones']
        self.heroes[hero_id]['rank'] = self.rank(hero_id) + 1
        self.count('upgrades')
        return True

    def enhance(self, item_id):
        item = self.items.get(item_id)
        gold = G.enhance_cost(item) if item else None
        if gold is None or not self.pay({'gold': gold}):
            return False
        item['enh'] = item.get('enh', 0) + 1
        self.count('enhances')
        return True

    # ------------------------------------------------------------ badges
    def can_upgrade(self, hero_id):
        """True if an ability level or the next ascension is affordable."""
        if self.can_ascend(hero_id):
            return True
        for a in self.upgradable_abilities(hero_id):
            cost = self.ability_cost(hero_id, a)
            if cost and self.can_afford(cost):
                return True
        return False

    def better_gear(self, hero_id):
        """Slots where a free item in the bag beats what the hero wears
        (or the slot is empty and something fits)."""
        from .units import hero_role
        role = hero_role(hero_id)
        worn = {i for h in self.heroes.values()
                for i in h.get('gear', {}).values()}
        slots = set()
        for item in self.items.values():
            if item['id'] in worn or not G.can_use(hero_id, item):
                continue
            current = self.equipped(hero_id, item['slot'])
            if current is None or G.score(item, role) > G.score(current, role) + 0.05:
                slots.add(item['slot'])
        return slots

    def needs_attention(self, hero_id):
        return self.can_upgrade(hero_id) or bool(self.better_gear(hero_id))

    # ------------------------------------------------------------ save
    def wallet_to_dict(self):
        return {'wallet': self.wallet, 'paid_stars': self.paid_stars,
                'claimed': self.claimed, 'stones': self.stones,
                'stars_by_rarity': True}

    def wallet_from_dict(self, d):
        self.init_wallet()
        for k in CURRENCIES:
            self.wallet[k] = int(d.get('wallet', {}).get(k, 0))
        self.paid_stars = dict(d.get('paid_stars', {}))
        self.claimed = list(d.get('claimed', []))
        self.stones = {k: int(v) for k, v in d.get('stones', {}).items()}
        if 'stones' not in d:
            self.convert_crystals(d)
        elif d.get('stars_by_rarity') is None:
            self.refund_promotions()
        # Older saves: stars earned before star gold existed are paid now.
        self.settle_star_gold()

    def convert_crystals(self, d):
        """Saves from before soul stones: unspent soul crystals become the
        starter's stones, and crystals spent on ranks are refunded as stones
        for that hero (ranks reset, since stars now start by rarity)."""
        c = cfg()
        per = c['soul_stones']['crystal_to_stones']
        crystals = int(d.get('wallet', {}).get('crystals', 0))
        starter = self.starter if self.starter in self.heroes else \
            next(iter(self.heroes))
        if crystals:
            self.give_stones(starter, crystals * per)
        for hid, h in self.heroes.items():
            spent = sum(OLD_RANK_CRYSTALS[:h.pop('rank', 0)])
            if spent:
                self.give_stones(hid, spent * per)

    def refund_promotions(self):
        """Saves from before stars started by rarity: promotions are undone
        and their soul stones and gold given back, since a hero's starting
        stars (and so the next step's cost) have changed."""
        costs = cfg()['ascension']['costs']
        for hid, h in self.heroes.items():
            for cost in costs[:h.pop('rank', 0)]:
                self.give_stones(hid, cost['stones'])
                self.give({'gold': cost['gold']})
