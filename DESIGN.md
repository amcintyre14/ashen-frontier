# Design summary (what is built)

The full plan is the Claude doc "Hero collector game plan". This file records
the rules as implemented, so code and plan stay in step.

## Heroes

- A hero = class (role, stat profile) + rarity + their own abilities and
  traits + name, epithet and bio. Class is shown on the card, never as a name.
- Core stats (HP, ATK, MAG, DEF, RES, SPD) = class level 1 value x rarity x
  (1 + 0.09 x (level - 1)). Secondary stats (CRIT Rate, CRIT Damage,
  Accuracy, Evasion, Effect Hit, Effect Resist, Healing Bonus) don't grow.
- Rarity multipliers: Common 0.85, Uncommon 0.92, Rare 1.00, Epic 1.10,
  Legendary 1.20 (`data/rarities.json`).
- Abilities unlock at 1/10/20/30/40/50, traits at 5/15/25/35/45. Abilities
  and traits past level 10 are designed (shown on cards) but not playable.

| Hero | Class | Role | Rarity |
| --- | --- | --- | --- |
| Darric Vane | Gladiator | Tank | Rare (starter) |
| Ysolde Ash | Fire Mage | Striker | Rare (starter) |
| Fenn Lark | Bard | Support | Rare (starter) |
| Mira Solenne | Cleric | Healer | Rare (starter) |
| Tobin Reed | Gladiator | Tank | Common (recruit) |
| Lio Flint | Fire Mage | Striker | Common (recruit) |
| Wren Tally | Bard | Support | Common (recruit) |
| Brother Aldo | Cleric | Healer | Common (recruit) |

## Combat

- Rounds: every living unit acts once, fastest SPD first (3% jitter).
- Damage = power x ability% x K / (K + defense), K = 50 + 10 x attacker
  level. ATK vs DEF for physical, MAG vs RES for spells. +/-5% variance.
- Crit: CRIT Rate chance, x CRIT Damage. Physical hits can miss:
  95% + Accuracy - Evasion (50-100%). Spells never miss.
- Debuffs (Taunt, Burn, Slow, Poison) land with chance + Effect Hit - Effect
  Resist (10-100%).
- Durations count the affected unit's own turns. Cooldowns tick at the start
  of the user's turn. Enemy specials start on cooldown.
- Enemies attack a Taunting hero, otherwise the most injured hero half the
  time and a random hero otherwise.

## Campaign

- World 1: 9 stages x 3 waves, bosses 1-3 and 1-6, mega boss 1-9, level cap
  10. Stage data in `data/campaign.json`.
- Stars: 0 falls = 3, 1 = 2, 2+ = 1. Best result kept.
- EXP to next level = 40 x level^1.5. Every party hero gets the stage EXP.
- Recruits: 1-1 and 1-2 offer Commons whose role the party lacks; 1-9 offers
  the unpicked starters. Recruits join at the strongest hero's level.

## Balance status (tools/balance_report.py, 40 fights per party)

At recommended level every stage clears 79% or more for every starter, with
3-star rates mostly 60% or more. Findings:

- The 1-9 mega boss needs a healer: parties with Mira or Aldo clear it 85-100%;
  parties without one clear it far less often.
- Two levels under, bosses 1-6 and 1-9 are walls (near 0%); normal stages
  sit around 30-100%.
- Parties with Mira as the starter are the strongest overall.

## Roadmap

| # | Milestone | Status |
| --- | --- | --- |
| 1a | Starters, World 1, combat, recruits, stars, levels to 10, auto, save, balance report | Done |
| 1b | Gear: 7 slots, Common to Rare drops, equip screen | Next |
| 2 | World 2, levels to 30, abilities 3-4 | |
| 3 | World 3, levels to 50, abilities 5-6, hero shards | |
| 4 | Summoning, Epic and Legendary heroes, gear sets | |
