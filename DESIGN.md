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
| Garrick Dunmore | Knight | Tank | Common (story recruit) |
| Sable Korr | Mercenary | Striker | Common (story recruit) |
| Nell Hartley | Field Medic | Healer | Common (story recruit) |

- Every hero has a normal **Attack** (80% of their class's attack stat: ATK,
  or MAG for Fire Mage and Cleric), always available. Every ability,
  including ability 1, has a cooldown (ability 1 = 2 turns).
- Recruit classes never reuse a starter's class.

## Class registry

`data/classes.json` is the single list of classes; a test fails if two
classes share a name. Each class belongs to one role, and a new hero always
points at an existing class or adds a new one there.

Naming approach, so names stay unique as the roster grows:

- Give each class a distinct weapon or discipline (Gladiator: short sword and
  buckler; Knight: heavy armor and kite shield; Paladin: holy magic and armor).
- Elemental casters share a family word with a prefix: Fire Mage, Frost Mage,
  Storm Mage.
- Keep a reserved list per role and take from it, so two ideas can't land on
  the same name.

| Role | In the game | Reserved for later |
| --- | --- | --- |
| Tank | Gladiator, Knight | Paladin, Sentinel, Juggernaut, Templar |
| Striker | Fire Mage, Mercenary | Frost Mage, Storm Mage, Duelist, Berserker, Assassin, Lancer, Ranger |
| Support | Bard | Dancer, Tactician, Enchanter, Hexer, Chronomancer |
| Healer | Cleric, Field Medic | Druid, Shaman, Apothecary, Lightbinder |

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
- Story recruits are fixed per starter (`story_recruits` in
  `data/campaign.json`) and join automatically after 1-1 and 1-2:
  Gladiator start gets a Striker and a Healer; Fire Mage or Bard start gets a
  Tank and a Healer; Cleric start gets a Tank and a Striker. 1-9 offers the
  unpicked starters. Recruits join at the strongest hero's level.

## Balance status (tools/balance_report.py, 60-80 fights per stage)

At recommended level, every stage clears 88% or more for every starter.
Findings:

- Parties with Nell (Darric's, Ysolde's and Fenn's) now get 3 stars on most
  stages 80-100% of the time, after the Quick Bandage buffs and regeneration.
  World 1 may be on the easy side for them.
- Mira's party (with Garrick and Sable) gets 3 stars least often: about 50%
  on 1-5 and 1-7.
- Fenn's party is the slowest: boss fights take about 32 turns per hero
  against about 24 for the others.

## Roadmap

| # | Milestone | Status |
| --- | --- | --- |
| 1a | Starters, World 1, combat, recruits, stars, levels to 10, auto, save, balance report | Done |
| 1b | Gear: 7 slots, Common to Rare drops, equip screen | Next |
| 2 | World 2, levels to 30, abilities 3-4 | |
| 3 | World 3, levels to 50, abilities 5-6, hero shards | |
| 4 | Summoning, Epic and Legendary heroes, gear sets | |
