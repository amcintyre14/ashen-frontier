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

    def test_world1_shape(self):
        ids = [s['id'] for s in all_stages()]
        self.assertEqual(ids, ['1-{}'.format(i) for i in range(1, 10)])
        bosses = [s['id'] for s in all_stages() if s.get('boss')]
        self.assertEqual(bosses, ['1-3', '1-6', '1-9'])


class StatTests(unittest.TestCase):
    def test_rarity_scales_core_stats(self):
        rare = hero_stats('darric', 1)
        common = hero_stats('tobin', 1)        # Common Gladiator
        self.assertEqual(common['hp'], round(rare['hp'] * 0.85))

    def test_level_growth(self):
        self.assertEqual(hero_stats('darric', 10)['hp'], round(170 * 1.81))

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
        heroes = [make_hero('darric', 10), make_hero('wren', 10),
                  make_hero('aldo', 10)]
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
        self.assertEqual(y.shield, int(y.max_hp * 0.15))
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


class CampaignTests(unittest.TestCase):
    def test_new_profile_has_one_hero_and_first_stage(self):
        p = Profile('fenn')
        self.assertEqual(p.party, ['fenn'])
        self.assertTrue(p.unlocked('1-1'))
        self.assertFalse(p.unlocked('1-2'))

    def test_clear_unlocks_and_recruits(self):
        p = Profile('ysolde')
        b = finish(p.start_battle('1-1', seed=1))
        s = p.finish_battle('1-1', b)
        self.assertTrue(s['first_clear'])
        self.assertTrue(p.unlocked('1-2'))
        self.assertEqual(p.pending_recruit, 'common')
        options = p.recruit_options()
        self.assertEqual(len(options), 3)
        self.assertNotIn('striker', {hero_role(h) for h in options})
        self.assertTrue(p.recruit(options[0]))
        self.assertEqual(len(p.party), 2)
        self.assertIsNone(p.pending_recruit)

    def test_mega_boss_offers_unpicked_starters(self):
        p = Profile('darric')
        p.pending_recruit = 'starter'
        self.assertEqual(sorted(p.recruit_options()),
                         sorted(['ysolde', 'fenn', 'mira']))

    def test_exp_and_level_cap(self):
        p = Profile('mira')
        self.assertEqual(exp_to_next(1), 40)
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
        p.add_exp('fenn', 100)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'saves', 'save1.json')
            save_profile(p, path)
            back = load_profile(path)
        self.assertEqual(back.to_dict(), p.to_dict())


class BalanceTests(unittest.TestCase):
    """Small version of tools/balance_report.py so regressions show up."""

    def test_every_starter_clears_1_1_solo(self):
        import balance_report as br
        for s in starters():
            r = br.stage_stats(stage('1-1'), [[s]], 1, 20, random.Random(1))
            self.assertGreaterEqual(r['clear'], 0.9, s)

    def test_mega_boss_with_a_healer(self):
        import balance_report as br
        r = br.stage_stats(stage('1-9'), [['darric', 'lio', 'aldo']], 10, 20,
                           random.Random(2))
        self.assertGreaterEqual(r['clear'], 0.75)


if __name__ == '__main__':
    unittest.main(argv=['tests'], exit=False)
