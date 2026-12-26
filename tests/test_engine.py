"""Engine tests. From the repo root:  python -m unittest discover tests
In Pythonista, open this file and tap Run."""
import os
import random
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))

from engine.auto import choose  # noqa: E402
from engine.campaign import (Profile, all_stages, exp_to_next,  # noqa: E402
                             load_profile, save_profile, stage, starters)
from engine.combat import Battle, stars_for  # noqa: E402
from engine.data import load  # noqa: E402
from engine.units import (hero_role, hero_stats, make_enemy,  # noqa: E402
                          make_hero, unlocked_abilities, unlocked_traits)

ONE_WAVE = {'id': 't', 'level': 1, 'exp': 10,
            'waves': [[['mossling', 1]]]}


def finish(battle, policy=choose, limit=500):
    for _ in range(limit):
        if battle.result:
            break
        battle.step()
        if battle.awaiting:
            battle.act(*policy(battle, battle.actor))
    return battle


class DataTests(unittest.TestCase):
    def test_four_rare_starters_one_per_role(self):
        ids = starters()
        self.assertEqual(len(ids), 4)
        self.assertEqual({load('heroes')[h]['rarity'] for h in ids}, {'rare'})
        self.assertEqual({hero_role(h) for h in ids},
                         {'tank', 'striker', 'support', 'healer'})

    def test_starters_have_6_abilities_and_5_traits_on_schedule(self):
        for h in starters():
            hero = load('heroes')[h]
            self.assertEqual([lv for _, lv in hero['abilities']],
                             [1, 10, 20, 30, 40, 50])
            self.assertEqual([lv for _, lv in hero['traits']],
                             [5, 15, 25, 35, 45])

    def test_every_reference_exists(self):
        ab, tr, en = load('abilities'), load('traits'), load('enemies')
        for h in load('heroes').values():
            for a, _ in h['abilities']:
                self.assertIn(a, ab)
            for t, _ in h['traits']:
                self.assertIn(t, tr)
        for e in en.values():
            for a in e['abilities']:
                self.assertIn(a, ab)
        for st in all_stages():
            self.assertEqual(len(st['waves']), 3, st['id'])
            for wave in st['waves']:
                for spec in wave:
                    self.assertIn(spec[0], en)

    def test_world_shape(self):
        for n, world in enumerate(load('campaign')['worlds'], 1):
            ids = [s['id'] for s in world['stages']]
            self.assertEqual(ids, ['{}-{}'.format(n, i) for i in range(1, 10)])
            bosses = [s['id'] for s in world['stages'] if s.get('boss')]
            self.assertEqual(bosses, ['{}-{}'.format(n, i) for i in (3, 6, 9)])
            levels = [s['level'] for s in world['stages']]
            self.assertEqual(levels, sorted(levels))
            self.assertLessEqual(levels[-1], world['level_cap'])

    def test_world2_follows_world1(self):
        p = Profile('darric')
        for s in load('campaign')['worlds'][0]['stages']:
            p.stars[s['id']] = 3
        self.assertTrue(p.unlocked('2-1'))
        self.assertFalse(p.unlocked('2-2'))
        self.assertEqual(p.story_cap(), 30)
        p.team['level'] = 70
        self.assertEqual(p.level_cap(), 30)

    def test_tamsin_joins_on_the_bench_when_the_party_is_full(self):
        p = Profile('darric')
        for h in ('sable', 'nell', 'ysolde', 'fenn'):
            p.add_hero(h)
        self.assertEqual(len(p.party), 5)
        for h in p.heroes.values():
            h['level'] = 14
        for s in all_stages()[:10]:
            p.stars[s['id']] = 3
        b = finish(p.start_battle('2-2', seed=2))
        if b.result != 'victory':
            b.result = 'victory'
        s = p.finish_battle('2-2', b, rng=random.Random(1))
        self.assertEqual(s['joined'], 'tamsin')
        self.assertIn('tamsin', p.heroes)
        self.assertNotIn('tamsin', p.party)
        self.assertEqual(p.heroes['tamsin']['level'], 1)      # joined at 1
        self.assertEqual(p.heroes['tamsin']['exp'], 0)
        p.set_party(['darric', 'tamsin', 'nell', 'ysolde', 'fenn', 'sable'])
        self.assertIn('tamsin', p.party)
        self.assertEqual(len(p.party), 5)      # never more than five

    def test_tamsin_fills_a_fifth_party_slot(self):
        p = Profile('darric')
        for h in ('sable', 'nell', 'ysolde'):
            p.add_hero(h)
        p.add_hero('tamsin')
        self.assertEqual(p.party[-1], 'tamsin')


class StatTests(unittest.TestCase):
    def test_rarity_scales_core_stats(self):
        knight = load('classes')['knight']['stats']
        garrick = hero_stats('garrick', 1)     # Common Knight
        self.assertEqual(garrick['hp'], round(knight['hp'] * 0.85))

    def test_recruit_classes_are_not_starter_classes(self):
        heroes = load('heroes')
        starter_classes = {heroes[h]['class'] for h in starters()}
        for h, d in heroes.items():
            if not d['starter']:
                self.assertNotIn(d['class'], starter_classes, h)

    def test_class_names_are_unique(self):
        names = [c['name'] for c in load('classes').values()]
        self.assertEqual(len(names), len(set(names)))

    def test_level_growth(self):
        self.assertEqual(hero_stats('darric', 10)['hp'], round(180 * 1.81))

    def test_secondary_stats_do_not_grow(self):
        self.assertEqual(hero_stats('ysolde', 1)['crit'],
                         hero_stats('ysolde', 10)['crit'])

    def test_unlock_schedule(self):
        self.assertEqual(unlocked_abilities('fenn', 9), ['quick_shot'])
        self.assertEqual(unlocked_abilities('fenn', 10),
                         ['quick_shot', 'song_of_valor'])
        self.assertEqual(unlocked_traits('fenn', 4), [])
        self.assertEqual(unlocked_traits('fenn', 5), ['travelers_tune'])

    def test_stat_trait(self):
        self.assertAlmostEqual(hero_stats('mira', 5)['heal_bonus'], 0.15)


class CombatTests(unittest.TestCase):
    def test_stars(self):
        self.assertEqual([stars_for(n) for n in (0, 1, 2, 3)], [3, 2, 1, 1])

    def test_three_waves_then_victory(self):
        b = finish(Battle([make_hero('darric', 10)], stage('1-1'), seed=1))
        self.assertEqual(b.result, 'victory')
        self.assertEqual(b.wave_index, 2)
        self.assertEqual(b.stars, 3)

    def test_fall_counts_and_sets_stars(self):
        heroes = [make_hero('darric', 10), make_hero('sable', 10),
                  make_hero('nell', 10)]
        b = Battle(heroes, ONE_WAVE, seed=2)
        heroes[1].hp = 0
        heroes[1].fallen = True
        finish(b)
        self.assertEqual(b.result, 'victory')
        self.assertEqual(b.stars, 2)

    def test_defeat(self):
        st = {'id': 't', 'level': 1, 'exp': 0,
              'waves': [[['old_rootjaw', 20]]] * 3}
        b = finish(Battle([make_hero('ysolde', 1)], st, seed=3))
        self.assertEqual(b.result, 'defeat')
        self.assertEqual(b.stars, 0)

    def test_taunt_forces_target(self):
        darric, ysolde = make_hero('darric', 5), make_hero('ysolde', 5)
        b = Battle([darric, ysolde], ONE_WAVE, seed=4)
        enemy = b.enemies[0]
        b._add_status(enemy, {'kind': 'taunt', 'source': darric, 'turns': 1})
        for _ in range(20):
            self.assertIs(b._enemy_target(enemy, [darric, ysolde]), darric)

    def test_cooldown(self):
        b = Battle([make_hero('fenn', 10)], ONE_WAVE, seed=5)
        while not b.awaiting:
            b.step()
        self.assertTrue(b.act('song_of_valor'))
        self.assertEqual(b.actor.cooldowns['song_of_valor'], 4)
        self.assertTrue(all(h.has('valor') for h in b.heroes))

    def test_buff_on_self_lasts_through_next_turn(self):
        b = Battle([make_hero('fenn', 10)], ONE_WAVE, seed=6)
        while not b.awaiting:
            b.step()
        b.act('song_of_valor')
        self.assertTrue(b.heroes[0].has('valor'))

    def test_shield_absorbs(self):
        y = make_hero('ysolde', 5)          # Ember Veil at level 5
        b = Battle([y], ONE_WAVE, seed=7)
        self.assertEqual(y.shield, int(y.max_hp * 0.2))
        b._hurt(b.enemies[0], y, 5, 'phys')
        self.assertEqual(y.hp, y.max_hp)

    def test_cannot_use_ability_on_cooldown_or_wrong_target(self):
        b = Battle([make_hero('mira', 10), make_hero('darric', 10)],
                   ONE_WAVE, seed=8)
        b.enemies[0].hp = b.enemies[0].max_hp = 10 ** 6
        for _ in range(50):
            if b.awaiting and b.actor.source_id == 'mira':
                break
            if b.awaiting:
                b.act('gladius_strike', b.enemies[0])
            b.step()
        self.assertFalse(b.act('mend', b.enemies[0]))   # heals allies only
        self.assertTrue(b.act('mend', b.heroes[1]))

    def test_summon_and_enrage(self):
        st = {'id': 't', 'level': 1, 'exp': 0,
              'waves': [[['gloomcap_matron', 7]], [['old_rootjaw', 11]],
                        [['mossling', 1]]]}
        b = Battle([make_hero(h, 10) for h in ('darric', 'mira', 'fenn')],
                   st, seed=9)
        summoned = enraged = False
        for _ in range(600):
            if b.result:
                break
            b.step()
            if b.awaiting:
                b.act(*choose(b, b.actor))
            for e in b.drain_events():
                summoned |= e['type'] == 'summon'
                enraged |= e['type'] == 'enrage'
        self.assertTrue(summoned)
        self.assertTrue(enraged)


class RegenTests(unittest.TestCase):
    def test_bandage_heals_then_regenerates_for_two_turns(self):
        nell, garrick = make_hero('nell', 10), make_hero('garrick', 10)
        b = Battle([nell, garrick], ONE_WAVE, seed=12)
        b.enemies[0].hp = b.enemies[0].max_hp = 10 ** 6
        b.enemies[0].base['atk'] = b.enemies[0].base['mag'] = 0
        garrick.hp = garrick.max_hp // 3
        while not (b.awaiting and b.actor is nell):
            if b.awaiting:
                b.act('attack', b.enemies[0])
            b.step()
        before = garrick.hp
        self.assertTrue(b.act('quick_bandage', garrick))
        after_heal = garrick.hp
        self.assertGreater(after_heal, before)
        self.assertTrue(garrick.has('regen'))
        ticks = []
        for _ in range(40):
            if b.awaiting and b.actor is garrick:
                hp = garrick.hp
                ticks.append(hp)
                b.act('attack', b.enemies[0])
            elif b.awaiting:
                b.act('attack', b.enemies[0])
            b.step()
            if len(ticks) == 3:
                break
        # Ticks happen at the start of Garrick's next two turns, then stop.
        gains = [ticks[0] - after_heal, ticks[1] - ticks[0], ticks[2] - ticks[1]]
        # The test enemy still deals 1-damage hits, so allow a little slack.
        lo, hi = int(garrick.max_hp * 0.04) - 2, round(garrick.max_hp * 0.08) + 1
        self.assertTrue(lo <= gains[0] <= hi, gains)
        self.assertTrue(lo <= gains[1] <= hi, gains)
        self.assertLessEqual(gains[2], 0, gains)
        self.assertFalse(garrick.has('regen'))


class SpriteDataTests(unittest.TestCase):
    """Every animation named in data/heroes.json must exist in the art."""

    def test_sprite_roles_point_at_real_frames(self):
        import json
        for hid, hero in load('heroes').items():
            info = hero.get('sprites')
            if not info:
                continue
            folder = os.path.join(ROOT, 'assets', 'heroes', info['set'])
            with open(os.path.join(folder, 'sprites.json')) as f:
                anims = json.load(f)['anims']
            counts = {k: v['frames'] for k, v in anims.items()}
            files = {k: v.get('file', k + '_{:02d}.png')
                     for k, v in anims.items()}
            # Frame files are named after the sheet, so a replaced sheet can
            # never show stale frames from Pythonista's image cache.
            for name in files.values():
                self.assertNotEqual(name, name.split('_')[0] + '_{:02d}.png')
            clips = []
            for key, spec in info.items():
                if key in ('set', 'abilities', 'scale', 'melee'):
                    continue
                clips += spec if isinstance(spec, list) else [spec]
            for spec in info.get('abilities', {}).values():
                clips += spec if isinstance(spec, list) else [spec]
            for clip in clips:
                anim = clip['anim'] if isinstance(clip, dict) else clip
                self.assertIn(anim, counts, (hid, anim))
                pattern = files[anim]
                for i in range(counts[anim]):
                    self.assertTrue(os.path.exists(os.path.join(
                        folder, pattern.format(i))), (hid, anim, i))
            for ab in info.get('abilities', {}):
                self.assertTrue(ab == 'attack' or ab in dict(hero['abilities']),
                                (hid, ab))


class AttackTests(unittest.TestCase):
    def test_every_hero_can_always_attack(self):
        for hid in load('heroes'):
            u = make_hero(hid, 1)
            self.assertEqual(u.abilities[-1], 'attack')
            self.assertEqual(load('abilities')['attack']['cd'], 0)

    def test_first_abilities_have_cooldowns(self):
        for hid, d in load('heroes').items():
            first = d['abilities'][0][0]
            self.assertGreater(load('abilities')[first]['cd'], 0, hid)

    def test_attack_uses_class_stat(self):
        self.assertEqual(make_hero('ysolde', 1).attack_stat, 'mag')
        self.assertEqual(make_hero('darric', 1).attack_stat, 'atk')

    def test_attack_usable_while_ability_on_cooldown(self):
        b = Battle([make_hero('darric', 1)], ONE_WAVE, seed=11)
        b.enemies[0].hp = b.enemies[0].max_hp = 10 ** 5
        while not b.awaiting:
            b.step()
        self.assertTrue(b.act('gladius_strike', b.enemies[0]))
        while not b.awaiting:
            b.step()
        self.assertFalse(b.act('gladius_strike', b.enemies[0]))
        self.assertTrue(b.act('attack', b.enemies[0]))


class CampaignTests(unittest.TestCase):
    def test_new_profile_has_one_hero_and_first_stage(self):
        p = Profile('fenn')
        self.assertEqual(p.party, ['fenn'])
        self.assertTrue(p.unlocked('1-1'))
        self.assertFalse(p.unlocked('1-2'))

    def test_story_recruits_are_fixed_by_starter(self):
        expected = {'darric': {'striker', 'healer'},
                    'ysolde': {'tank', 'healer'},
                    'fenn': {'tank', 'healer'},
                    'mira': {'tank', 'striker'}}
        for starter, roles in expected.items():
            p = Profile(starter)
            for sid in ('1-1', '1-2'):
                for hid in p.heroes:
                    p.heroes[hid]['level'] = 4      # comfortably over-leveled
                b = finish(p.start_battle(sid, seed=1))
                s = p.finish_battle(sid, b)
                self.assertEqual(s['result'], 'victory', (starter, sid))
                self.assertIsNotNone(s['joined'])
                self.assertEqual(p.pending_join, s['joined'])
                p.pending_join = None
            self.assertEqual(len(p.party), 3)
            self.assertEqual({hero_role(h) for h in p.party[1:]}, roles)
            self.assertEqual(p.recruit_options(), [])

    def test_starter_levels_up_after_first_stage(self):
        for starter in starters():
            p = Profile(starter)
            b = finish(p.start_battle('1-1', seed=4))
            s = p.finish_battle('1-1', b)
            self.assertEqual(s['result'], 'victory', starter)
            self.assertEqual(p.heroes[starter]['level'], 2, starter)
            self.assertIn((starter, 2, []), s['levels'])

    def test_replaying_a_stage_does_not_recruit_again(self):
        p = Profile('mira')
        p.finish_battle('1-1', finish(p.start_battle('1-1', seed=2)))
        s = p.finish_battle('1-1', finish(p.start_battle('1-1', seed=3)))
        self.assertIsNone(s['joined'])
        self.assertEqual(len(p.heroes), 2)

    def test_old_save_with_removed_heroes_loads(self):
        old = {'starter': 'fenn', 'party': ['fenn', 'wren', 'aldo'],
               'heroes': {'fenn': {'level': 3, 'exp': 0},
                          'wren': {'level': 3, 'exp': 0}},
               'stars': {'1-1': 3}, 'pending_recruit': 'common'}
        p = Profile.from_dict(old)
        self.assertEqual(p.party, ['fenn'])
        self.assertIsNone(p.pending_recruit)

    def test_mega_boss_offers_unpicked_starters(self):
        p = Profile('darric')
        p.pending_recruit = 'starter'
        self.assertEqual(sorted(p.recruit_options()),
                         sorted(['ysolde', 'fenn', 'mira']))

    def test_exp_and_level_cap(self):
        p = Profile('mira')
        self.assertEqual(exp_to_next(1), 40)
        p.team['level'] = 3
        p.add_exp('mira', 10 ** 6)
        self.assertEqual(p.heroes['mira']['level'], 3)     # Team Level cap
        p.team['level'] = 50
        gained = p.add_exp('mira', 10 ** 6)
        self.assertEqual(p.heroes['mira']['level'], 10)    # World 1 cap
        self.assertEqual(gained[-1], 10)

    def test_best_stars_kept(self):
        p = Profile('darric')
        p.stars['1-1'] = 3

        class Fake:
            result, stars, fallen = 'victory', 1, 2
        p.finish_battle('1-1', Fake())
        self.assertEqual(p.stars['1-1'], 3)

    def test_save_round_trip(self):
        p = Profile('fenn')
        p.stars['1-1'] = 2
        p.settle_star_gold()
        p.add_exp('fenn', 100)
        p.wallet['tomes'] = 4
        p.claimed.append('w1:9')
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'saves', 'save1.json')
            save_profile(p, path)
            back = load_profile(path)
        self.assertEqual(back.to_dict(), p.to_dict())


class GearTests(unittest.TestCase):
    def setUp(self):
        from engine import gear
        self.G = gear
        self.rng = random.Random(5)

    def add(self, p, slot, rarity='common', level=5, kind=None):
        it = self.G.make_item(p.next_item_id, slot, rarity, level, self.rng,
                              kind)
        p.next_item_id += 1
        p.items[it['id']] = it
        return it

    def test_rarity_sets_bonus_stat_count_and_strength(self):
        for rarity, n in (('common', 0), ('uncommon', 1), ('rare', 2)):
            it = self.G.make_item(1, 'body', rarity, 10, self.rng)
            self.assertEqual(len(it['bonus']), n)
            self.assertEqual(it['main'][0], 'hp')
        lo = [self.G.make_item(1, 'body', 'common', 10, self.rng)['main'][1]
              for _ in range(30)]
        hi = [self.G.make_item(1, 'body', 'rare', 10, self.rng)['main'][1]
              for _ in range(30)]
        self.assertGreater(min(hi), max(lo) * 1.0)

    def test_every_slot_and_kind_makes_items(self):
        for slot in self.G.slot_order():
            it = self.G.make_item(1, slot, 'rare', 3, self.rng)
            self.assertTrue(it['name'])
            self.assertEqual(it['kind'] is None, slot != 'weapon')
        for c in load('classes').values():
            self.assertIn(c['weapon'], load('gear')['weapon_kinds'])

    def test_gear_raises_stats_and_power_follows_attack_stat(self):
        p = Profile('ysolde')
        p.heroes['ysolde']['level'] = 5
        staff = self.add(p, 'weapon', 'rare', 5, 'staff')
        body = self.add(p, 'body', 'rare', 5)
        before = hero_stats('ysolde', 5)
        self.assertTrue(p.equip('ysolde', staff['id']))
        self.assertTrue(p.equip('ysolde', body['id']))
        after = hero_stats('ysolde', 5, p.gear_of('ysolde'))
        self.assertEqual(after['mag'], before['mag'] + staff['main'][1])
        self.assertEqual(after['atk'], before['atk'])
        self.assertGreater(after['hp'], before['hp'])
        unit = p.start_battle('1-1').heroes[0]
        self.assertEqual(unit.max_hp, after['hp'])

    def test_weapons_only_fit_their_class(self):
        p = Profile('darric')
        p.add_hero('ysolde')
        bow = self.add(p, 'weapon', kind='bow')
        sword = self.add(p, 'weapon', kind='sword')
        self.assertFalse(p.equip('darric', bow['id']))
        self.assertTrue(p.equip('darric', sword['id']))
        self.assertEqual(p.items_for('ysolde', 'weapon'), [])

    def test_equipping_moves_an_item_and_discard_removes_it(self):
        p = Profile('darric')
        p.add_hero('ysolde')
        ring = self.add(p, 'ring')
        p.equip('darric', ring['id'])
        p.equip('ysolde', ring['id'])
        self.assertIsNone(p.equipped('darric', 'ring'))
        self.assertEqual(p.wearer(ring['id']), 'ysolde')
        p.discard(ring['id'])
        self.assertIsNone(p.equipped('ysolde', 'ring'))
        self.assertNotIn(ring['id'], p.items)

    def test_unequip_all_returns_everything_to_the_bag(self):
        p = Profile('darric')
        for slot in ('weapon', 'head', 'ring'):
            p.equip('darric', self.add(p, slot, kind='sword')['id'])
        self.assertEqual(p.unequip_all('darric'), 3)
        self.assertEqual(p.gear_of('darric'), [])
        self.assertEqual(len(p.items), 3)

    def test_scrapping_pays_gold_and_bulk_scrap_spares_worn_items(self):
        p = Profile('darric')
        worn = self.add(p, 'head', 'common', 10)
        p.equip('darric', worn['id'])
        spare = [self.add(p, 'ring', 'common', 10) for _ in range(3)]
        keep = self.add(p, 'ring', 'rare', 10)
        per = load('rewards')['scrap_gold']['common'] * 10
        n, gold = p.scrap_unused('common')
        self.assertEqual((n, gold), (3, 3 * per))
        self.assertEqual(p.wallet['gold'], 3 * per)
        self.assertIn(worn['id'], p.items)
        self.assertIn(keep['id'], p.items)
        for it in spare:
            self.assertNotIn(it['id'], p.items)

    def test_scrapping_refunds_half_of_enhancing(self):
        from engine import gear as G
        p = Profile('darric')
        it = self.add(p, 'body', 'rare', 10)
        base = G.scrap_value(it)
        spent = G.enhance_cost(it)
        p.wallet['gold'] = spent
        p.enhance(it['id'])
        self.assertEqual(G.scrap_value(it), base + spent // 2)

    def test_auto_equip_picks_better_items_and_leaves_others_gear(self):
        p = Profile('darric')
        p.add_hero('mira')
        worse = self.add(p, 'legs', 'common', 1)
        better = self.add(p, 'legs', 'rare', 10)
        taken = self.add(p, 'head', 'rare', 10)
        p.equip('darric', worse['id'])
        p.equip('mira', taken['id'])
        p.auto_equip('darric')
        self.assertEqual(p.equipped('darric', 'legs'), better)
        self.assertEqual(p.wearer(taken['id']), 'mira')

    def test_victory_drops_loot_that_fits_the_party(self):
        p = Profile('fenn')
        b = finish(p.start_battle('1-1', seed=3))
        self.assertEqual(b.result, 'victory')
        s = p.finish_battle('1-1', b, rng=random.Random(1))
        self.assertGreaterEqual(len(s['loot']), 1)      # first clear bonus
        kinds = {load('classes')[load('heroes')[h]['class']]['weapon']
                 for h in p.party}
        for iid in s['loot']:
            it = p.items[iid]
            self.assertEqual(it['level'], 1)
            if it['slot'] == 'weapon':
                self.assertIn(it['kind'], kinds)

    def test_mega_boss_always_drops(self):
        from engine import gear
        st = stage('1-9')
        for seed in range(20):
            drops = gear.roll_drops(st, 'mega', ['sword'], False, 1,
                                    random.Random(seed))
            self.assertGreaterEqual(len(drops), 2)

    def test_bag_limit(self):
        p = Profile('darric')
        for _ in range(p.bag_limit()):
            self.add(p, 'ring')
        b = finish(p.start_battle('1-1', seed=3))
        s = p.finish_battle('1-1', b, rng=random.Random(1))
        self.assertEqual(s['loot'], [])
        self.assertGreater(s['bag_full'], 0)

    def test_gear_saves_and_loads(self):
        p = Profile('darric')
        it = self.add(p, 'weapon', 'rare', 4, 'sword')
        p.equip('darric', it['id'])
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'save1.json')
            save_profile(p, path)
            back = load_profile(path)
        self.assertEqual(back.to_dict(), p.to_dict())
        self.assertEqual(back.gear_of('darric'), [it])
        self.assertGreater(back.next_item_id, it['id'])

    def test_save_without_gear_loads(self):
        p = Profile.from_dict({'starter': 'mira',
                               'heroes': {'mira': {'level': 3, 'exp': 0}},
                               'party': ['mira']})
        self.assertEqual(p.items, {})
        self.assertEqual(p.gear_of('mira'), [])


class MidLevelSkillTests(unittest.TestCase):
    """Abilities unlocked at 20 and 30 and traits at 15 and 25."""

    def battle(self, heroes, enemies, level=30, seed=1):
        stage_ = {'id': 't', 'level': level, 'exp': 0,
                  'waves': [[[e, level] for e in enemies]]}
        units = [make_hero(h, level) for h in heroes]
        return Battle(units, stage_, seed=seed)

    def test_every_ability_and_trait_to_level_30_is_playable(self):
        abilities, traits = load('abilities'), load('traits')
        for hid, h in load('heroes').items():
            for a, lv in h['abilities']:
                if lv <= 30:
                    self.assertTrue(abilities[a]['effects'], (hid, a))
            for t, lv in h['traits']:
                if lv <= 30:
                    self.assertNotEqual(traits[t]['type'], 'design', (hid, t))

    def test_every_hero_wins_a_level_30_fight_on_auto(self):
        for hid in load('heroes'):
            wins = 0
            for seed in range(4):
                b = finish(self.battle([hid], ['mossling', 'mossling'],
                                       seed=seed))
                wins += b.result == 'victory'
            self.assertGreaterEqual(wins, 3, hid)

    def test_sleep_skips_a_turn_and_damage_wakes(self):
        b = self.battle(['fenn'], ['mossling', 'mossling'])
        e = b.enemies[0]
        b._add_status(e, {'kind': 'sleep', 'debuff': True})
        b._hurt(b.heroes[0], e, 1, 'phys')
        self.assertFalse(e.has('sleep'))
        b._add_status(e, {'kind': 'sleep', 'debuff': True})
        hp_before = b.heroes[0].hp
        b.queue = [e]
        b.step()
        self.assertFalse(e.has('sleep'))
        self.assertEqual(b.heroes[0].hp, hp_before)

    def test_bosses_are_immune_to_sleep(self):
        b = self.battle(['fenn'], ['briarback'])
        b.actor = b.heroes[0]
        b._use(b.heroes[0], 'lullaby', None)
        self.assertFalse(b.enemies[0].has('sleep'))

    def test_cleanse_removes_debuffs_only(self):
        b = self.battle(['nell', 'darric'], ['mossling'])
        d = b.heroes[1]
        b._apply_debuff(b.enemies[0], d, {'type': 'dot', 'status': 'poison',
                                         'stat': 'mag', 'pct': 0.2,
                                         'turns': 2})
        b._add_status(d, {'kind': 'valor', 'stat': 'atk', 'pct': 0.2,
                          'turns': 2})
        b.actor = b.heroes[0]
        b._use(b.heroes[0], 'antidote', d)
        self.assertFalse(d.has('poison'))
        self.assertTrue(d.has('valor'))

    def test_ignite_hits_harder_on_burning_targets(self):
        def hit(burning):
            b = self.battle(['ysolde'], ['bramble_boar'], seed=4)
            e = b.enemies[0]
            if burning:
                b._add_status(e, {'kind': 'burn', 'dmg': 1, 'turns': 2})
            before = e.hp
            b.rng.random = lambda: 0.99          # no crit
            b._attack(b.heroes[0], e, load('abilities')['ignite']['effects'][0])
            return before - e.hp
        self.assertGreater(hit(True), hit(False) * 1.3)

    def test_flurry_hits_four_times(self):
        b = self.battle(['sable'], ['bramble_boar', 'bramble_boar'])
        b.actor = b.heroes[0]
        b._use(b.heroes[0], 'flurry', None)
        hits = [e for e in b.events if e['type'] in ('damage', 'miss')
                and e.get('source') is b.heroes[0]]
        self.assertEqual(len(hits), 4)

    def test_buff_extend_and_flat_secondary_buffs(self):
        b = self.battle(['fenn', 'sable'], ['mossling'], level=25)
        b.actor = None
        b._use(b.heroes[0], 'song_of_valor', None)
        self.assertEqual(b.heroes[1].status('valor')['turns'], 3)  # Resonance
        before = b.heroes[1].stat('eva')
        b._use(b.heroes[1], 'evasive_step', None)
        self.assertAlmostEqual(b.heroes[1].stat('eva'), before + 0.3)

    def test_bodyguard_takes_part_of_hits_on_the_most_injured(self):
        b = self.battle(['garrick', 'ysolde'], ['bramble_boar'], level=15)
        g, y = b.heroes
        y.hp = y.max_hp // 3
        b.rng.random = lambda: 0.0               # always hits
        g_before = g.hp
        b._attack(b.enemies[0], y, {'stat': 'atk', 'pct': 1.0})
        self.assertLess(g.hp, g_before)

    def test_fire_shield_burns_attackers(self):
        b = self.battle(['ysolde'], ['bramble_boar'])
        b.actor = b.heroes[0]
        b._use(b.heroes[0], 'fire_shield', None)
        b.rng.random = lambda: 0.0
        b._attack(b.enemies[0], b.heroes[0], {'stat': 'atk', 'pct': 1.0})
        self.assertTrue(b.enemies[0].has('burn'))

    def test_radiance_turns_overhealing_into_a_capped_shield(self):
        b = self.battle(['mira', 'darric'], ['mossling'], level=25)
        d = b.heroes[1]
        b._heal(b.heroes[0], d, d.max_hp)
        self.assertEqual(d.shield, int(d.max_hp * 0.10))

    def test_riposte_counters_a_dodge(self):
        b = self.battle(['darric'], ['bramble_boar'], level=25)
        e = b.enemies[0]
        b.rng.random = lambda: 0.999             # always misses
        before = e.hp
        b._attack(e, b.heroes[0], {'stat': 'atk', 'pct': 1.0})
        self.assertLess(e.hp, before)


class EconomyTests(unittest.TestCase):
    def cleared(self, starter='darric', worlds=1):
        p = Profile(starter)
        for s in all_stages()[:9 * worlds]:
            p.stars[s['id']] = 3
        p.settle_star_gold()
        return p

    def test_new_stars_pay_gold_once(self):
        p = Profile('darric')
        b = finish(p.start_battle('1-1', seed=3))
        s = p.finish_battle('1-1', b, rng=random.Random(1))
        r = load('rewards')
        star_gold = s['stars'] * r['star_gold_per_level'] * 1
        self.assertEqual(s['star_gold'], star_gold)
        self.assertGreaterEqual(p.wallet['gold'],
                                star_gold + r['win_gold_per_level'])
        b = finish(p.start_battle('1-1', seed=3))
        s2 = p.finish_battle('1-1', b, rng=random.Random(1))
        self.assertEqual(s2['star_gold'], 0 if s2['stars'] <= s['stars']
                         else s2['star_gold'])

    def test_resting_heroes_earn_half_exp(self):
        p = Profile('darric')
        for h in ('sable', 'nell', 'ysolde', 'tamsin', 'fenn'):
            p.add_hero(h)
        self.assertNotIn('fenn', p.party)
        b = finish(p.start_battle('1-1', seed=3))
        s = p.finish_battle('1-1', b, rng=random.Random(1))
        exp = load('campaign')['worlds'][0]['stages'][0]['exp']
        self.assertEqual(s['resting_exp'], exp // 2)
        self.assertEqual(p.heroes['fenn']['exp'], exp // 2)
        self.assertEqual(p.heroes['darric']['level'], 2)   # 45 EXP: one level

    def test_badges(self):
        from engine import gear as G
        p = Profile('darric')
        self.assertFalse(p.needs_attention('darric'))
        it = G.make_item(1, 'ring', 'common', 1, random.Random(1))
        p.items[1] = it
        self.assertEqual(p.better_gear('darric'), {'ring'})
        p.equip('darric', 1)
        self.assertEqual(p.better_gear('darric'), set())
        p.wallet.update(gold=300, tomes=1)
        self.assertTrue(p.can_upgrade('darric'))

    def test_old_saves_get_gold_for_earned_stars(self):
        p = Profile.from_dict({'starter': 'mira',
                               'heroes': {'mira': {'level': 3, 'exp': 0}},
                               'party': ['mira'], 'stars': {'1-1': 3}})
        self.assertEqual(p.wallet['gold'],
                         3 * load('rewards')['star_gold_per_level'])
        back = Profile.from_dict(p.to_dict())
        self.assertEqual(back.wallet['gold'], p.wallet['gold'])

    def test_milestones_claim_once_and_chests_give_a_full_set(self):
        p = self.cleared()
        self.assertEqual(p.claimable('w1'), 3)
        self.assertIsNone(p.claim('w1:18'))            # chest needs a hero
        got = p.claim('w1:18', set_for='darric', rng=random.Random(2))
        self.assertEqual(len(got['items']), 7)
        items = [p.items[i] for i in got['items']]
        self.assertEqual({i['slot'] for i in items}, set(load('gear')['slot_order']))
        self.assertTrue(all(i['rarity'] == 'uncommon' for i in items))
        weapon = [i for i in items if i['slot'] == 'weapon'][0]
        self.assertEqual(weapon['kind'], 'sword')
        self.assertIsNone(p.claim('w1:18', set_for='darric'))
        self.assertEqual(p.claimable('w1'), 2)
        self.assertIsNone(p.claim('w1:9'))              # stones need a hero
        got = p.claim('w1:9', set_for='darric')
        self.assertEqual(got['wallet']['gems'], 20)
        self.assertEqual(p.stones_of('darric'), 10 + 15)

    def test_unreached_milestones_cannot_be_claimed(self):
        p = Profile('darric')
        p.stars['1-1'] = 3
        self.assertIsNone(p.claim('w1:9'))

    def test_ability_levels_cost_tomes_and_gold_and_add_power(self):
        p = Profile('ysolde')
        self.assertFalse(p.level_ability('ysolde', 'firebolt'))
        p.wallet.update(gold=100000, tomes=100)
        for _ in range(10):
            p.level_ability('ysolde', 'firebolt')
        self.assertEqual(p.ability_level('ysolde', 'firebolt'), 5)
        spent = load('rewards')['ability_levels']['costs']
        self.assertEqual(p.wallet['tomes'], 100 - sum(c['tomes'] for c in spent))
        self.assertFalse(p.level_ability('ysolde', 'meteor'))   # not unlocked
        b = p.start_battle('1-1', seed=1)
        y = b.heroes[0]
        self.assertEqual(b.cooldown(y, 'firebolt'), 1)
        from engine.combat import scaled_ability
        ab = scaled_ability(load('abilities')['firebolt'], 5)
        self.assertAlmostEqual(ab['effects'][0]['pct'], 1.1 * 1.32)

    def test_heroes_start_with_stars_by_rarity(self):
        p = Profile('darric')                 # Rare
        p.add_hero('sable')                   # Common
        self.assertEqual(p.hero_stars('darric'), 3)
        self.assertEqual(p.hero_stars('sable'), 1)
        self.assertEqual(p.ascend_cost('darric')['stones'], 100)
        self.assertEqual(p.ascend_cost('sable')['stones'], 20)

    def test_ascension_uses_the_heros_own_soul_stones(self):
        p = Profile('darric')
        p.add_hero('sable')
        p.wallet.update(gold=100000)
        before = hero_stats('sable', 1)
        p.give_stones('darric', 500)                # someone else's stones
        self.assertFalse(p.ascend('sable'))
        p.give_stones('sable', 19)
        self.assertFalse(p.ascend('sable'))
        p.give_stones('sable', 1)
        self.assertTrue(p.ascend('sable'))
        self.assertEqual((p.hero_stars('sable'), p.stones_of('sable')),
                         (2, 0))
        self.assertEqual(p.wallet['gold'], 99000)
        p.give_stones('sable', 50 + 100 + 150 + 99)
        for _ in range(6):
            p.ascend('sable')
        self.assertEqual(p.hero_stars('sable'), 5)
        self.assertEqual(p.stones_of('sable'), 99)
        self.assertIsNone(p.ascend_cost('sable'))
        p.party = ['sable']
        unit = p.start_battle('1-1').heroes[0]
        self.assertEqual(unit.max_hp, hero_stats('sable', 1, rank=4)['hp'])
        self.assertAlmostEqual(unit.max_hp / before['hp'], 1.24, delta=0.01)
        # a Rare hero needs only two promotions: 100 then 150 stones
        for _ in range(3):
            p.ascend('darric')
        self.assertEqual(p.hero_stars('darric'), 5)
        self.assertEqual(p.stones_of('darric'), 250)

    def test_only_boss_stages_drop_one_stone_for_your_heroes(self):
        p = Profile('darric')
        self.assertEqual(p.stone_heroes('1-1'), [])
        self.assertEqual([p.stone_heroes(s) for s in ('1-3', '1-6', '1-9')],
                         [['sable'], ['nell'], ['darric']])
        self.assertEqual(Profile('mira').stone_heroes('1-6'), ['sable'])
        self.assertEqual(p.stone_heroes('2-9'), [])     # no recruited starter
        p.add_hero('ysolde')
        self.assertEqual(p.stone_heroes('2-9'), ['ysolde'])
        got = {}
        for i in range(200):
            for sid in ('1-1', '1-3'):
                s = {'stars': 1, 'wallet': {}}
                p.battle_rewards(stage(sid), s, 3, random.Random(i))
                for hid, n in s.get('stones', {}).items():
                    self.assertEqual(n, 1)
                    got[hid] = got.get(hid, 0) + n
        self.assertEqual(got, {})             # Sable hasn't joined yet
        p.add_hero('sable')
        for i in range(200):
            s = {'stars': 1, 'wallet': {}}
            p.battle_rewards(stage('1-3'), s, 3, random.Random(i))
            for hid, n in s.get('stones', {}).items():
                got[hid] = got.get(hid, 0) + n
        self.assertEqual(list(got), ['sable'])
        self.assertTrue(35 < got['sable'] < 65)      # Common: 25% of 200

    def test_rarer_stones_drop_less_often(self):
        p = Profile('darric')
        p.add_hero('sable')
        self.assertEqual(p.stone_chance('sable'), 0.25)    # Common
        self.assertEqual(p.stone_chance('darric'), 0.15)   # Rare
        wins = {'1-3': 0, '1-9': 0}
        for i in range(600):
            for sid in wins:
                s = {'stars': 1, 'wallet': {}}
                p.battle_rewards(stage(sid), s, 3, random.Random(i * 7 + 1))
                wins[sid] += sum(s.get('stones', {}).values())
        self.assertGreater(wins['1-3'], wins['1-9'])

    def test_old_saves_turn_crystals_into_stones(self):
        p = Profile('ysolde')
        p.heroes['ysolde']['rank'] = 2           # paid 3 + 6 crystals
        d = p.to_dict()
        del d['stones']
        d['wallet']['crystals'] = 7
        back = Profile.from_dict(d)
        self.assertEqual(back.hero_stars('ysolde'), 3)
        self.assertEqual(back.stones_of('ysolde'), (7 + 9) * 5)

    def test_promotions_from_before_rarity_stars_are_refunded(self):
        p = Profile('ysolde')
        p.heroes['ysolde']['rank'] = 1
        d = p.to_dict()
        del d['stars_by_rarity']
        back = Profile.from_dict(d)
        self.assertEqual(back.hero_stars('ysolde'), 3)
        self.assertEqual(back.stones_of('ysolde'), 20)
        self.assertEqual(back.wallet['gold'], 1000)

    def test_enhancing_gear(self):
        from engine import gear as G
        p = Profile('darric')
        it = G.make_item(1, 'body', 'rare', 10, random.Random(1))
        p.items[1] = it
        base = G.item_stats(it)['hp']
        cost = G.enhance_cost(it)
        self.assertFalse(p.enhance(1))
        p.wallet['gold'] = cost
        self.assertTrue(p.enhance(1))
        self.assertEqual(p.wallet['gold'], 0)
        self.assertEqual(G.item_stats(it)['hp'], round(base * 1.1))
        self.assertEqual(G.display_name(it), '+1 ' + it['name'])


class BattleFeelTests(unittest.TestCase):
    def test_boss_waves_announce_the_boss(self):
        p = Profile('darric')
        p.heroes['darric']['level'] = 10
        b = p.start_battle('1-3', seed=1)
        while b.wave_index < 2 and not b.result:
            b.step()
            if b.awaiting:
                b.act(*choose(b, b.actor))
        bosses = [e for e in b.events if e['type'] == 'boss']
        self.assertEqual(len(bosses), 1)
        self.assertTrue(bosses[0]['intro'])

    def test_bosses_warn_a_turn_before_a_big_attack(self):
        st = {'id': 't', 'level': 10, 'exp': 0,
              'waves': [[['cindermaw', 10]]]}
        b = Battle([make_hero('darric', 30)], st, seed=2)
        seen = []
        for _ in range(200):
            if b.result:
                break
            b.step()
            for e in b.drain_events():
                if e['type'] in ('telegraph', 'action') and \
                        not e['unit'].is_hero:
                    seen.append(e['type'] if e['type'] == 'telegraph'
                                else e['ability'])
            if b.awaiting:
                b.act('attack', b.enemies[0])
        self.assertIn('telegraph', seen)
        for i, x in enumerate(seen[:-1]):     # the fight may end first
            if x == 'telegraph':
                self.assertEqual(seen[i + 1], 'Ash Breath')

    def test_upcoming_lists_the_turn_order(self):
        b = Battle([make_hero(h, 5) for h in ('darric', 'fenn')],
                   ONE_WAVE, seed=1)
        order = b.upcoming(6)
        self.assertEqual(len(order), 6)
        self.assertTrue(all(u.alive for u in order))


class HubTests(unittest.TestCase):
    def profile(self, day='2026-12-26'):
        p = Profile('darric')
        p.clock = day
        return p

    def cleared(self, p):
        for st in all_stages()[:9]:
            p.stars[st['id']] = 3
        p.settle_star_gold()
        for h in p.heroes.values():
            h['level'] = 10

    def test_power_rises_with_level_gear_and_upgrades(self):
        from engine import gear as G
        p = self.profile()
        base = p.hero_power('darric')
        p.heroes['darric']['level'] = 5
        lv5 = p.hero_power('darric')
        self.assertGreater(lv5, base)
        it = G.make_item(1, 'body', 'rare', 5, random.Random(1))
        p.items[1] = it
        p.equip('darric', 1)
        self.assertGreater(p.hero_power('darric'), lv5)
        have, need, verdict = p.power_check('1-1')
        self.assertEqual(verdict, 'good')
        self.assertEqual(p.power_check('2-9')[2], 'low')

    def test_base_power_matches_an_unequipped_level_1_hero(self):
        from engine.hub import base_power
        p = self.profile()
        self.assertEqual(base_power('darric'), p.hero_power('darric'))
        self.assertEqual(base_power('darric'), 567)
        self.assertGreater(base_power('mira'), 0)      # not owned

    def test_sweep_needs_three_stars_and_pays_win_rewards(self):
        p = self.profile()
        self.assertIsNone(p.sweep('1-1'))
        self.cleared(p)
        gold = p.wallet['gold']
        s = p.sweep('1-5', rng=random.Random(2))
        self.assertTrue(s['swept'])
        self.assertEqual(s['star_gold'], 0)
        self.assertEqual(p.wallet['gold'] - gold, s['wallet']['gold'])
        self.assertEqual(p.sweeps_left(), 9)

    def test_sweeps_cost_gems_after_the_free_ones(self):
        p = self.profile()
        self.cleared(p)
        p.wallet['gems'] = 0
        for _ in range(10):
            self.assertIsNotNone(p.sweep('1-1', rng=random.Random(1)))
        self.assertIsNone(p.sweep('1-1'))
        p.wallet['gems'] = 5
        self.assertIsNotNone(p.sweep('1-1', rng=random.Random(1)))
        self.assertEqual(p.wallet['gems'], 0)
        p.clock = '2026-12-27'
        self.assertEqual(p.sweeps_left(), 10)

    def test_shop_changes_daily_and_sells_once_a_day(self):
        p = self.profile()
        a = [o['id'] for o in p.shop_offers()]
        self.assertEqual(a, [o['id'] for o in p.shop_offers()])
        days = {tuple(o['id'] for o in self.profile('2026-12-%02d' % d)
                      .shop_offers()) for d in range(1, 20)}
        self.assertGreater(len(days), 1)
        p.wallet.update(gold=100000, gems=1000)
        offer = p.shop_offers()[0]
        hero = None if not (offer.get('item') or offer.get('set')) else 'darric'
        self.assertIsNotNone(p.buy(offer['id'], hero))
        self.assertEqual(p.offer_state(offer), 'sold')
        self.assertIsNone(p.buy(offer['id'], hero))
        self.assertIsNotNone(p.buy('bag'))
        self.assertEqual(p.bag_limit(), 110)

    def test_shop_sells_single_stones_priced_by_rarity(self):
        p = self.profile()
        p.add_hero('sable')
        offers = {o['stone_hero']: o for o in p.shop_offers()
                  if o.get('stone_hero')}
        self.assertEqual(set(offers), {'darric', 'sable'})
        self.assertEqual(offers['sable']['cost'], {'gold': 10000})
        self.assertEqual(offers['darric']['cost'], {'gems': 100})
        p.wallet.update(gold=10000)
        self.assertIsNotNone(p.buy('stone_sable'))
        self.assertEqual(p.stones_of('sable'), 1)
        self.assertEqual(p.wallet['gold'], 0)
        self.assertIsNone(p.buy('stone_darric'))      # no gems
        self.assertIsNone(p.buy('stone_sable'))       # once a day

    def test_gear_offers_fit_the_chosen_hero(self):
        p = self.profile()
        p.add_hero('ysolde')
        p.wallet.update(gems=1000)
        for d in range(1, 40):
            p.clock = '2026-11-%02d' % (d % 28 + 1) if d < 29 else \
                '2026-10-%02d' % (d - 28)
            offer = next((o for o in p.shop_offers() if o.get('set')), None)
            if offer:
                got = p.buy(offer['id'], 'ysolde')
                items = [p.items[i] for i in got['items']]
                self.assertEqual(len(items), 7)
                weapon = [i for i in items if i['slot'] == 'weapon'][0]
                self.assertEqual(weapon['kind'], 'staff')
                return
        self.fail('no gear set offered in 39 days')

    def test_daily_goals_count_and_pay_once(self):
        p = self.profile()
        goals = p.todays_goals()
        self.assertEqual(len(goals), 3)
        for g_, _, _ in goals:
            p.count(g_['key'], g_['count'])
        gems = p.wallet['gems']
        for g_, done, claimed in p.todays_goals():
            self.assertEqual(done, g_['count'])
            p.claim_goal(g_['id'])
        self.assertIsNone(p.claim_goal(goals[0][0]['id']))
        self.assertTrue(p.all_done_ready())
        p.claim_all_done()
        self.assertFalse(p.all_done_ready())
        self.assertGreater(p.wallet['gems'], gems)

    def test_login_track_advances_once_a_day(self):
        p = self.profile('2026-12-01')
        self.assertEqual(p.login_reward(), load('hub')['login'][0])
        self.assertIsNotNone(p.claim_login())
        self.assertIsNone(p.claim_login())
        p.clock = '2026-12-02'
        self.assertEqual(p.login['day'] if p.new_day() else 0, 2)
        for d in range(3, 10):
            p.clock = '2026-12-%02d' % d
            p.new_day()
        self.assertEqual(p.login['day'], 2)          # 7 days, then again

    def test_login_stones_go_to_the_hero_picked(self):
        p = self.profile('2026-12-01')
        for d in range(1, 6):
            p.clock = '2026-12-%02d' % d
            p.new_day()
        self.assertEqual(p.login['day'], 5)
        self.assertIsNone(p.claim_login())            # needs a hero
        self.assertIsNotNone(p.claim_login('darric'))
        self.assertEqual(p.stones_of('darric'), 10)

    def test_locked_items_are_never_scrapped(self):
        from engine import gear as G
        p = self.profile()
        it = G.make_item(1, 'ring', 'common', 3, random.Random(1))
        p.items[1] = it
        p.toggle_lock(1)
        self.assertEqual(p.discard(1), 0)
        self.assertEqual(p.scrap_unused('common'), (0, 0))
        self.assertIn(1, p.items)

    def test_hub_state_saves(self):
        p = self.profile()
        p.count('wins', 2)
        p.bag_extra = 20
        p.tip_seen('gear')
        back = Profile.from_dict(p.to_dict())
        back.clock = p.clock
        self.assertEqual(back.daily['counts']['wins'], 2)
        self.assertEqual(back.bag_limit(), 120)
        self.assertTrue(back.tip_seen('gear'))


class TeamTests(unittest.TestCase):
    def profile(self):
        p = Profile('darric')
        p.clock = '2026-12-26'
        p.time_now = 1000000.0
        p.init_team()
        return p

    def test_team_exp_curve_and_level_ups(self):
        from engine.team import team_exp_to_next
        self.assertEqual([team_exp_to_next(n) for n in (1, 4, 9)], [5, 10, 15])
        p = self.profile()
        before = p.stamina()
        self.assertEqual(p.add_team_exp(5 + 3), [2])
        self.assertEqual((p.team_level, p.team['exp']), (2, 3))
        self.assertEqual(p.stamina(), before + 10)    # level-up Stamina

    def test_a_win_spends_stamina_for_team_exp(self):
        p = self.profile()
        start = p.stamina()
        b = finish(p.start_battle('1-1', seed=4))
        s = p.finish_battle('1-1', b)
        self.assertEqual(s['team']['exp'], 6)
        self.assertEqual(s['team']['levels'], [2])
        self.assertEqual(p.stamina(), start - 6 + 10)
        self.assertEqual(p.heroes['darric']['level'], 2)

    def test_a_defeat_costs_one_stamina(self):
        p = self.profile()
        start = p.stamina()

        class Lost:
            result, stars, fallen = 'defeat', 0, 5
        s = p.finish_battle('1-3', Lost())
        self.assertEqual(p.stamina(), start - 1)
        self.assertEqual(s['team']['exp'], 1)

    def test_stamina_refills_over_time_up_to_the_max(self):
        p = self.profile()
        full = p.max_stamina()
        self.assertEqual(full, 52)
        p.team['stamina'] = full - 20
        p.team['stamina_time'] = p.time_now
        self.assertEqual(p.stamina(), full - 20)
        p.time_now += 5 * 60 * 3 + 30                 # 3 refills and a bit
        self.assertEqual(p.stamina(), full - 17)
        self.assertEqual(p.next_stamina_in(), 270)
        p.time_now += 10 ** 6
        self.assertEqual(p.stamina(), p.max_stamina())

    def test_stages_need_stamina_and_cost_more_in_world_2(self):
        p = self.profile()
        self.assertEqual((p.stage_cost('1-1'), p.stage_cost('2-1')), (6, 10))
        p.team['stamina'] = 5
        self.assertFalse(p.can_start_stage('1-1'))
        p.stars['1-1'] = 3
        self.assertFalse(p.can_sweep('1-1'))

    def test_refills_cost_gems_a_few_times_a_day(self):
        p = self.profile()
        p.wallet['gems'] = 1000
        start = p.stamina()
        for _ in range(5):
            self.assertTrue(p.refill_stamina())
        self.assertFalse(p.refill_stamina())
        self.assertEqual(p.stamina(), start + 5 * 60)
        self.assertEqual(p.wallet['gems'], 1000 - 5 * 30)

    def test_daily_goals_give_team_exp(self):
        p = self.profile()
        for g_, _, _ in p.todays_goals():
            p.count(g_['key'], g_['count'])
        got = p.claim_goal(p.todays_goals()[0][0]['id'])
        self.assertEqual(got['team_exp'], 10)
        self.assertEqual(p.team_level, 2)

    def test_a_hero_who_joins_gets_no_exp_from_that_battle(self):
        p = self.profile()
        b = finish(p.start_battle('1-1', seed=4))
        s = p.finish_battle('1-1', b)
        self.assertEqual(s['joined'], 'sable')
        self.assertEqual(p.heroes['sable'], {'level': 1, 'exp': 0, 'gear': {}})
        self.assertEqual(p.heroes['darric']['level'], 2)
        self.assertNotIn('sable', [h for h, _, _ in s['levels']])

    def test_heroes_held_by_the_team_keep_earning_exp(self):
        p = self.profile()
        self.assertEqual(p.heroes['darric'], {'level': 1, 'exp': 0, 'gear': {}})
        self.assertFalse(p.held_by_team('darric'))     # a new game: 0 EXP
        p.add_exp('darric', 25)
        self.assertEqual(p.heroes['darric']['exp'], 25)
        p.add_exp('darric', 500)
        self.assertEqual((p.heroes['darric']['level'],
                          p.heroes['darric']['exp']), (1, 39))
        self.assertTrue(p.held_by_team('darric'))
        p.add_team_exp(5)                               # Team Level 2
        self.assertEqual(p.add_exp('darric', 1), [2])

    def test_new_heroes_start_at_level_1(self):
        p = self.profile()
        p.heroes['darric']['level'] = 9
        p.add_hero('sable')
        self.assertEqual(p.heroes['sable']['level'], 1)

    def test_old_saves_get_a_team_level_matching_their_heroes(self):
        p = self.profile()
        p.heroes['darric']['level'] = 12
        d = p.to_dict()
        del d['team']
        back = Profile.from_dict(d)
        self.assertEqual(back.team_level, 12)
        self.assertEqual(back.stamina(), back.max_stamina())

    def test_team_saves(self):
        p = self.profile()
        p.add_team_exp(40)
        back = Profile.from_dict(p.to_dict())
        self.assertEqual(back.team, p.team)


class ArenaTests(unittest.TestCase):
    def profile(self):
        p = Profile('darric')
        p.clock = '2026-12-26'
        for h in ('sable', 'nell'):
            p.add_hero(h)
        for h in p.heroes.values():
            h['level'] = 10
        return p

    def fight(self, p, index, seed=1):
        b = p.start_arena(index, seed=seed)
        n = 0
        while not b.result and n < 6000:
            b.step()
            if b.awaiting:
                b.act(*choose(b, b.actor))
            n += 1
        return b

    def test_arena_opens_at_team_level_10(self):
        p = self.profile()
        p.team['level'] = 9
        self.assertFalse(p.arena_open())
        self.assertIsNone(p.start_arena(0))
        p.team['level'] = 10
        self.assertTrue(p.arena_open())

    def test_rivals_are_hero_teams_scaled_to_your_power(self):
        from engine.arena import team_power
        p = self.profile()
        rivals = p.arena_rivals(random.Random(3))
        self.assertEqual([r['difficulty'] for r in rivals],
                         ['weaker', 'even', 'stronger'])
        for r in rivals:
            self.assertEqual(len(r['heroes']), len(p.party))
            units = p.rival_units(r)
            self.assertTrue(all(not u.is_hero and u.smart for u in units))
            self.assertAlmostEqual(team_power(units) / r['power'], 1, delta=0.03)
        self.assertLess(rivals[0]['power'], p.party_power())
        self.assertGreater(rivals[2]['power'], p.party_power())

    def test_five_free_fights_then_gems(self):
        p = self.profile()
        p.team['level'] = 10
        for _ in range(5):
            self.assertIsNotNone(p.start_arena(0))
        self.assertEqual(p.arena_fights_left(), 0)
        self.assertIsNone(p.start_arena(0))
        p.wallet['gems'] = 20
        self.assertIsNotNone(p.start_arena(0))
        self.assertEqual(p.wallet['gems'], 0)
        p.clock = '2026-12-27'
        self.assertEqual(p.arena_fights_left(), 5)

    def test_rival_heroes_fight_back_and_results_pay(self):
        p = self.profile()
        p.team['level'] = 10
        b = self.fight(p, 0)
        self.assertIn(b.result, ('victory', 'defeat'))
        self.assertTrue(any('Rival' in line for line in b.log))
        old = [r['name'] for r in p.arena['rivals']]
        s = p.finish_arena(b)
        won = b.result == 'victory'
        self.assertEqual(p.wallet['arena'], 15 if won else 5)
        self.assertEqual(p.arena['rating'], 1008 if won else 994)
        self.assertNotEqual(old, [r['name'] for r in p.arena['rivals']])
        self.assertTrue(s['arena'])

    def test_arena_shop_sells_gear_and_stone_packs_for_rare_heroes(self):
        p = self.profile()
        p.wallet['arena'] = 2000
        packs = {o['stone_hero'] for o in p.arena_offers()
                 if o.get('stone_hero')}
        self.assertEqual(packs, {'darric'})        # Sable and Nell are Common
        self.assertIsNotNone(p.arena_buy('pack_darric'))
        self.assertEqual(p.stones_of('darric'), 5)
        self.assertIsNone(p.arena_buy('pack_darric'))   # once a day
        self.assertIsNone(p.arena_buy('a_rare_set'))    # needs a hero
        got = p.arena_buy('a_rare_set', 'darric', random.Random(1))
        self.assertEqual(len(got['items']), 7)
        self.assertEqual(p.wallet['arena'], 2000 - 250 - 700)

    def test_arena_saves(self):
        p = self.profile()
        p.arena['rating'] = 1234
        p.arena_rivals(random.Random(1))
        back = Profile.from_dict(p.to_dict())
        self.assertEqual(back.arena['rating'], 1234)
        self.assertEqual(back.arena['rivals'], p.arena['rivals'])


class RecorderTests(unittest.TestCase):
    def fight(self, stage_id='1-3', seed=2):
        from engine.recorder import BattleRecorder
        p = Profile('darric')
        for h in ('sable', 'nell'):
            p.add_hero(h)
        for h in p.heroes.values():
            h['level'] = 5
        p.team['level'] = 10
        b = p.start_battle(stage_id, seed=seed)
        rec = BattleRecorder(b, p, stage_id, auto=True)
        n = 0
        while not b.result and n < 6000:
            b.step()
            rec.observe(b.drain_events())     # as the battle screen does
            if b.awaiting:
                b.act(*choose(b, b.actor))
            n += 1
        rec.observe(b.drain_events())
        return p, b, rec.finish(p.finish_battle(stage_id, b))

    def test_record_adds_up(self):
        p, b, r = self.fight()
        self.assertEqual(r['result'], b.result)
        self.assertEqual(r['rounds'], b.round)
        self.assertEqual(r['hero_turns'], b.hero_turns)
        heroes = [u for u in r['units'] if u['side'] == 'hero']
        foes = [u for u in r['units'] if u['side'] == 'foe']
        self.assertEqual(len(heroes), 3)
        # every point of damage is dealt by someone and taken by someone
        dealt = sum(u['dealt'] for u in r['units'])
        taken = sum(u['taken'] for u in r['units'])
        self.assertEqual(dealt, taken)
        self.assertEqual(sum(u['turns'] for u in heroes), b.hero_turns)
        if b.result == 'victory':
            self.assertTrue(all(u['fell_round'] for u in foes))
        self.assertTrue(any(u['boss'] for u in foes))
        self.assertIn('rewards', r)

    def test_regen_healing_counts_for_the_caster(self):
        p, b, r = self.fight()
        units = {u['id']: u for u in r['units'] if u['side'] == 'hero'}
        # Sable has no healing of her own: Nell's regen ticks are Nell's
        self.assertEqual(units['sable']['healed'], 0)
        self.assertGreater(units['nell']['healed'], 0)

    def test_report_text_has_the_key_numbers(self):
        from engine.recorder import report_text, overview_text
        p, b, r = self.fight()
        text = report_text([r])
        self.assertIn('## 1-3 Briarback Den | campaign', text)
        self.assertIn('rounds {}'.format(b.round), text)
        self.assertIn('Darric L5', text)
        self.assertIn('BOSS', text)
        self.assertIn('fights | wins', overview_text([r, r]))

    def test_record_has_balance_details(self):
        p, b, r = self.fight('1-3', seed=5)
        heroes = [u for u in r['units'] if u['side'] == 'hero']
        foes = [u for u in r['units'] if u['side'] == 'foe']
        self.assertTrue(r['build'].startswith('v'))
        self.assertIn('stamina', r['before'])
        self.assertEqual(r['best_before'], 0)
        self.assertEqual(sum(u['foe_hit_share'] for u in heroes) // 10, 10)
        # overkill only on finishing blows, never more than was dealt
        self.assertTrue(all(0 <= u['overkill'] <= u['dealt']
                            for u in r['units']))
        if b.result == 'victory':
            self.assertTrue(sum(u['overkill'] for u in heroes) > 0)
        self.assertTrue(all(0 <= u['min_hp'] <= 100 for u in r['units']))
        darric = next(u for u in heroes if u['id'] == 'darric')
        self.assertGreater(darric['debuffs_tried'], 0)      # taunts
        self.assertGreater(darric['taunted_attacks'], 0)
        self.assertLessEqual(darric['taunt_held'], darric['taunted_attacks'])
        nell = next(u for u in heroes if u['id'] == 'nell')
        self.assertIn('regen', [k for h in heroes for k in h['uptime']])
        self.assertGreaterEqual(nell['overheal'], 0)
        self.assertEqual(r['party'][0]['stats']['hp'],
                         b.heroes[0].base['hp'])
        self.assertTrue(foes)

    def test_defeats_say_how_close_they_were(self):
        from engine.recorder import BattleRecorder, report_text
        p = Profile('darric')
        p.team['level'] = 10
        b = p.start_battle('1-9', seed=1)
        rec = BattleRecorder(b, p, '1-9')
        while not b.result:
            b.step()
            rec.observe(b.drain_events())     # as the battle screen does
            if b.awaiting:
                b.act(*choose(b, b.actor))
        r = rec.finish()
        self.assertEqual(r['result'], 'defeat')
        self.assertNotIn('closest', r)        # nobody standing
        self.assertIn('foe_hp', r['lost'])
        self.assertIn('Lost on wave', report_text([r]))

    def test_context_counts_attempts_and_time(self):
        from engine.recorder import add_context
        a = {'stage': '1-1', 'mode': 'campaign', 'ts': 1000}
        b = {'stage': '1-2', 'mode': 'campaign', 'ts': 1600}
        c = {'stage': '1-1', 'mode': 'campaign', 'ts': 1720}
        add_context(a, [])
        add_context(b, [a])
        add_context(c, [a, b])
        self.assertEqual((a['attempt'], b['attempt'], c['attempt']), (1, 1, 2))
        self.assertEqual(c['since_last_min'], 2)

    def test_arena_fights_record_rival_heroes(self):
        from engine.recorder import BattleRecorder, report_text
        p = Profile('darric')
        for h in ('sable', 'nell'):
            p.add_hero(h)
        p.team['level'] = 10
        b = p.start_arena(1, seed=3)
        rec = BattleRecorder(b, p, 'arena', mode='arena',
                             extra={'rival': 'X', 'difficulty': 'even'})
        while not b.result:
            b.step()
            rec.observe(b.drain_events())     # as the battle screen does
            if b.awaiting:
                b.act(*choose(b, b.actor))
        text = report_text([rec.finish()])
        self.assertIn('Rival', text)
        self.assertIn('vs X (even)', text)

    def test_log_file_keeps_the_newest_records(self):
        from engine import recorder
        p, b, r = self.fight()
        path = os.path.join(tempfile.mkdtemp(), 'battle_log.jsonl')
        old = recorder.MAX_RECORDS
        recorder.MAX_RECORDS = 3
        try:
            for i in range(5):
                recorder.append_record(path, dict(r, rounds=i))
        finally:
            recorder.MAX_RECORDS = old
        back = recorder.read_records(path)
        self.assertEqual([x['rounds'] for x in back], [2, 3, 4])
        self.assertEqual(recorder.read_records(path + '.missing'), [])


class ScreenDataTests(unittest.TestCase):
    def test_every_stage_panel_builds(self):
        """The stage panel must handle every wave format (elites too)."""
        stubs = os.path.join(os.path.dirname(__file__), 'stubs')
        if stubs not in sys.path:
            sys.path.insert(0, stubs)
        try:
            import scenes.game as G
        except ImportError as e:      # e.g. no PIL for the stub's Texture
            self.skipTest(str(e))
        g = G.GameScene()
        g.size = (1024, 768)
        g.save_path = os.path.join(tempfile.mkdtemp(), 'save1.json')
        g.setup()
        g.choose_starter('darric')
        g.profile.tips = ['campaign']
        for st in all_stages():
            g.profile.stars[st['id']] = 3
        for st in all_stages():
            g.show_home()
            g.screen.open_panel(st['id'])      # must not raise


class BalanceTests(unittest.TestCase):
    """Small version of tools/balance_report.py so regressions show up."""

    def test_every_starter_clears_1_1_solo(self):
        import balance_report as br
        for s in starters():
            r = br.stage_stats(stage('1-1'), [[s]], 1, 20, random.Random(1))
            self.assertGreaterEqual(r['clear'], 0.9, s)

    def test_mega_boss_with_a_healer(self):
        import balance_report as br
        for s in starters():
            party = br.parties_for(s, 8)
            r = br.stage_stats(stage('1-9'), party, 10, 20, random.Random(2))
            self.assertGreaterEqual(r['clear'], 0.75, s)


if __name__ == '__main__':
    unittest.main(argv=['tests'], exit=False)
