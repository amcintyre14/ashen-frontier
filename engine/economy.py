"""Currencies, star rewards and upgrades, mixed into the Profile.

Currencies: gold, gems, soul crystals and ability tomes (data/rewards.json).
Stars pay out three ways: gold for every new star on a stage, a bundle for
the first 3 stars on a boss stage, and milestone chests per world at 9, 18
and 27 stars. Gold, crystals and tomes buy upgrades: ability levels,
ascension ranks and gear enhancing.
"""
from . import gear as G
from .data import load
from .units import unlocked_abilities, playable

CURRENCIES = ('gold', 'gems', 'crystals', 'tomes')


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

    def can_afford(self, cost):
        return all(self.wallet.get(k, 0) >= v for k, v in cost.items())

    def pay(self, cost):
        if not self.can_afford(cost):
            return False
        for k, v in cost.items():
            self.wallet[k] -= v
        return True

    def give(self, bundle, into=None):
        """Add currencies from a reward dict; returns what was added."""
        got = {}
        for k in CURRENCIES:
            if bundle.get(k):
                self.wallet[k] += bundle[k]
                got[k] = bundle[k]
        if into is not None:
            for k, v in got.items():
                into[k] = into.get(k, 0) + v
        return got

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
        and random tome and crystal drops. Recorded in summary['wallet']."""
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
        """Claim a reached milestone. A gear chest needs set_for, the hero
        whose weapon kind the set's weapon will be. Returns
        {'wallet': {...}, 'items': [ids]} or None."""
        import random
        world_id = key.split(':')[0]
        for k, m, ok, done in self.milestones(world_id):
            if k != key:
                continue
            if not ok or done:
                return None
            if m.get('chest') and set_for not in self.heroes:
                return None
            out = {'wallet': {}, 'items': []}
            self.give(m, out['wallet'])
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
        ids = []
        for slot in G.slot_order():
            item = G.make_item(self.next_item_id, slot, rarity, level, rng,
                               G.class_weapon(hero_id))
            self.next_item_id += 1
            self.items[item['id']] = item
            ids.append(item['id'])
        return ids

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
        return True

    def rank(self, hero_id):
        return self.heroes[hero_id].get('rank', 0)

    def ascend_cost(self, hero_id):
        c = cfg()['ascension']
        r = self.rank(hero_id)
        return dict(c['costs'][r]) if r < c['max'] else None

    def ascend(self, hero_id):
        cost = self.ascend_cost(hero_id)
        if cost is None or not self.pay(cost):
            return False
        self.heroes[hero_id]['rank'] = self.rank(hero_id) + 1
        return True

    def enhance(self, item_id):
        item = self.items.get(item_id)
        gold = G.enhance_cost(item) if item else None
        if gold is None or not self.pay({'gold': gold}):
            return False
        item['enh'] = item.get('enh', 0) + 1
        return True

    # ------------------------------------------------------------ badges
    def can_upgrade(self, hero_id):
        """True if an ability level or the next ascension is affordable."""
        cost = self.ascend_cost(hero_id)
        if cost and self.can_afford(cost):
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
                'claimed': self.claimed}

    def wallet_from_dict(self, d):
        self.init_wallet()
        for k in CURRENCIES:
            self.wallet[k] = int(d.get('wallet', {}).get(k, 0))
        self.paid_stars = dict(d.get('paid_stars', {}))
        self.claimed = list(d.get('claimed', []))
        # Older saves: stars earned before star gold existed are paid now.
        self.settle_star_gold()
