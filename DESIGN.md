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
- Abilities unlock at 1/10/20/30/40/50, traits at 5/15/25/35/45. Everything
  up to level 30 is playable; abilities 5-6 and traits 4-5 (levels 35-50) are
  designed (shown on cards) but not playable yet.

| Hero | Class | Role | Rarity |
| --- | --- | --- | --- |
| Darric Vane | Gladiator | Tank | Rare (starter) |
| Ysolde Ash | Fire Mage | Striker | Rare (starter) |
| Fenn Lark | Bard | Support | Rare (starter) |
| Mira Solenne | Cleric | Healer | Rare (starter) |
| Garrick Dunmore | Knight | Tank | Common (story recruit) |
| Sable Korr | Mercenary | Striker | Common (story recruit) |
| Nell Hartley | Field Medic | Healer | Common (story recruit) |
| Tamsin Reed | Alchemist | Support | Common (joins after 2-2, everyone) |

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
| Support | Bard, Alchemist | Dancer, Tactician, Enchanter, Hexer, Chronomancer |
| Healer | Cleric, Field Medic | Druid, Shaman, Lightbinder |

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
- Level 15-30 mechanics: Sleep (skips the next turn, damage wakes, bosses
  immune), Cleanse (removes debuffs: Burn, Poison, Bleed, stat debuffs,
  Sleep), Bleed (damage over time), flat buffs to secondary stats (Evasion),
  random multi-hits, bonus damage against Burning targets, Fire Shield (burns
  attackers). Traits: counters on dodge (Riposte), Bodyguard (takes 30% of
  hits on the most injured ally), overhealing becomes a capped Shield
  (Radiance), Burn and debuff boosts, longer buffs or debuffs, bonus damage
  against low-HP or debuffed enemies, stronger heals on badly hurt allies.
- Auto-battle priorities: heal, cleanse and group heals, taunts, guards when
  hurt, buffs, Sleep and area debuffs, burst and area attacks, then the
  basic ability (`engine/auto.py`).

## Campaign

- World 1, the Mossgate Wilds: 9 stages x 3 waves, bosses 1-3 and 1-6, mega
  boss 1-9, level cap 10. World 2, the Ashen Reach (volcanic badlands):
  stages 2-1 to 2-9 at recommended levels 12-30, bosses 2-3 (Cindermaw), 2-6
  (Ash Widow, summons Ember Bats) and mega boss 2-9 (Kiln Colossus, enrages
  at half HP); level cap 30. Clearing 1-9 opens World 2, and the world
  screen switches between open worlds. Stage data in `data/campaign.json`.
- Party: up to 5 heroes fight; the Party screen swaps resting heroes in and
  out. Only party heroes earn EXP.
- Stars: 0 falls = 3, 1 = 2, 2+ = 1. Best result kept.
- Every stage has a name (shown on its button and in the battle title).
- Auto and Speed (1x, 2x, 3x) unlock on a stage after its first clear. The
  results screen has Again (replay the stage, Auto and Speed kept; hidden
  while a new hero waits to be met) and Continue.
- Resting heroes (owned, not in the party) earn 50% of a win's EXP.
- Battle feedback: a white flash on the unit hit, bigger damage numbers
  (crits larger, gold, with "!"), a screen shake on crits and boss hits, a
  turn-order bar of the next 7 units under the title, turns left on every
  status, a cooldown badge (and level) on each ability button, and sound
  effects (`data/sounds.json`, Pythonista's built-in effects) with a Sound
  button in battle. Sound, Auto and Speed are remembered in
  `settings.json` next to the saves.
- Bosses enter with a banner and a line (`intro` in `data/enemies.json`).
  A boss's big area attack is announced a turn ahead (`telegraph` in
  `data/abilities.json`: Thorn Volley, Uproot, Ash Breath, Eruption) with
  a Warning banner and CHARGING on the boss; auto-battle braces for it
  (guards and group heals). Enrage shows a banner and shakes the screen.
- EXP to next level = 40 x level^1.5. Every party hero gets the stage EXP.
- Story recruits are fixed per starter (`story_recruits` in
  `data/campaign.json`) and join automatically after 1-1 and 1-2:
  Gladiator start gets a Striker and a Healer; Fire Mage or Bard start gets a
  Tank and a Healer; Cleric start gets a Tank and a Striker. 1-9 offers the
  unpicked starters. Recruits join at the strongest hero's level. Tamsin Reed
  (Alchemist) joins every player after 2-2; with a full party she rests
  until swapped in.

## Gear

Seven slots: Weapon, Head, Body, Hands, Legs, Feet, Ring. Each slot has a
main stat (Weapon: Power, which adds to ATK or MAG, whichever the hero
attacks with; Head: RES; Body: HP; Hands: CRIT Rate; Legs: DEF; Feet: SPD;
Ring: one of Power, HP, CRIT Damage, Healing Bonus, Effect Hit, Effect
Resist). Uncommon items add 1 bonus stat and Rare items 2, and rarity
multiplies every value (x1.00 / x1.15 / x1.30). Item level = the stage's
recommended level, so later stages drop stronger gear. Weapons come in
kinds and each class wields one kind (Gladiator and Knight: swords,
Mercenary: twin blades, Fire Mage: staves, Bard: bows, Cleric: maces,
Field Medic: knives); weapon drops are always a kind someone in the party
can use.

Drops per victory: normal stages 75% + 25% chance of an item, bosses 1 +
50%, the mega boss 2 + 50%, plus 1 extra on a first clear. A 3-star win
doubles the chance of Rare. The bag holds 100 items; Scrap throws one
away. Auto-equip fills each slot with the best free item for the hero's
role. All numbers are in data/gear.json.

## Stars, currencies and upgrades

All numbers are in `data/rewards.json`.

- Currencies: Gold, Gems, Ability Tomes, plus Soul Stones, which belong to
  one hero each (like Heroes Charge). Gems buy shop offers, extra sweeps and
  bag space, and later summons; the others buy upgrades.
- Scrapping an item pays 2/4/8/16 gold x its level (Common to Epic) plus
  half the gold spent enhancing it. The gear screen can scrap every unworn
  Common or Uncommon item at once (two taps).
- Red dots mark heroes with an affordable upgrade or better unworn gear (on
  the party panel, the profile's Gear and Upgrades buttons, the gear
  screen's hero tabs and slots).
- Every win pays 15 x the stage's level in gold. Every new star on a stage
  pays 25 x the stage's level (once per star; saves from before this get
  paid for the stars they already have). The first 3-star clear of a boss
  stage gives 1 tome. Any win has an
  8% chance of a tome (doubled on boss stages).
- Soul stones (rewards.json soul_stones): only boss stages drop them, one
  hero each, following your own story: 1-3 your first story recruit, 1-6
  your second, 1-9 your starter; 2-3 Tamsin, 2-6 your first recruit, 2-9
  the starter you recruited after 1-9. A win has a small chance of 1 stone
  (never more), by rarity: Common 25%, Uncommon 20%, Rare 15%, Epic 10%,
  Legendary 5%, and only for a hero you have. The stage panel shows whose
  stone it is; sweeping a 3-star boss farms it. Star chests and login
  days 5 and 7 give stones for a hero you pick. The shop sells single stones for 2 of your
  heroes each day (once each), priced by the hero's rarity: Common 10,000
  gold, Uncommon 50,000 gold; Rare 100, Epic 200, Legendary 400 gems (gems
  only). The Arena shop sells 5-stone packs for Rare and better heroes
  (see Arena). More stone sources will come later. Old saves: each unspent
  soul crystal became 5 of the starter's stones.
- Star Rewards: each world has chests at 9, 18 and 27 stars, claimed once
  from the Star Rewards screen. World 1: 500/1,000/2,000 gold, 20/30/50
  gems, 3/5/8 tomes, 10/15/25 soul stones, an Uncommon gear set at 18 and a Rare set
  at 27. World 2: 2,500/5,000/10,000 gold, 30/50/100 gems, 6/10/15 tomes,
  20/30/40 soul stones, Uncommon, Rare and Epic sets. A gear set is all 7 slots at the
  strongest hero's level (within the world's levels), with the weapon for a
  hero the player picks.
- Ability levels 1-5 (Upgrades screen): +8% damage, healing, shields and
  damage over time per level; level 5 also cuts the cooldown by 1 (never
  below 1). Costs 1/2/3/5 tomes and 300/700/1,500/3,000 gold.
- Hero stars (Upgrades screen, Promote): a hero starts with stars by
  rarity: Common 1, Uncommon 2, Rare 3, Epic 4, Legendary 5; 5 is the top.
  Each star gained by promotion adds 6% to every core stat (rarity is
  already in the base stats, so starting stars add nothing). A step costs
  that hero's own soul stones: 20 for 2 stars, 50 for 3, 100 for 4, 150 for
  5, plus 1,000/3,000/6,000/10,000 gold. So a Common hero needs 320 stones
  to reach 5 stars (+24%), a Rare hero 250 (+12%). Saves from before this
  had their promotions undone and the stones and gold refunded.
- Gear enhance +1 to +5 (gear screen, equipped item): +10% to all the item's
  stats per level. Gold = (25 + 5 x item level) x (n + 1) x rarity (Common 1,
  Uncommon 1.5, Rare 2, Epic 3).
- Rough income with every stage 3-starred and about two wins per stage:
  World 1 about 8,000 gold, World 2 about 37,000; about 55 tomes. Story
  play gives each party hero roughly 15-35 soul stones from drops, plus 140
  from chests for heroes you pick; 5 stars takes sweeping that hero's stages
  for weeks, so promotions are long-term goals.
  Balance reports don't include upgrades; they make fights easier.

## Hub (data/hub.json)

- Tab bar on every hub screen: Campaign, Heroes, Bag, Arena, Shop, Rewards,
  Help. The Heroes tab lists every hero: yours first (rarity, then power),
  then the ones you have yet to meet, greyed out. Tapping one of those
  shows their card at level 1 with base stats and power, without Gear,
  Upgrades or the EXP bar.
  Red dots on Heroes (an upgrade or better gear waiting) and Rewards (a
  chest, goal or login reward to claim). One-time tips on the first visit
  to Campaign, Heroes, Bag and Shop (kept in the save).
- Power (engine/hub.py): weighted sum of a hero's stats with gear and rank
  (HP 0.3, ATK/MAG 4, DEF/RES 2.5, SPD 1.5, rates 150-300), times 1 + 2% per
  ability level above 1. A stage recommends the power of its expected party
  (1 hero on 1-1, 2 on 1-2, 3 in the rest of World 1, 4 on 2-1 and 2-2, 5
  after) of average heroes at the stage's level, with Uncommon gear in World
  2, times 0.9. Ready at 100% or more, close at 85%, risky below.
- Stage panel: name, best stars, power check, foes by wave, rewards, Fight
  and Sweep. Sweep needs 3 stars and pays a normal win (EXP, gold, a loot
  roll, soul stones and the tome chance); no new stars. 10 free a day, then 5
  gems each.
- Bag: base 100 items, +10 per 50 gems in the shop (up to +100). Locked
  items can't be scrapped one at a time or in bulk.
- Shop: 4 daily offers drawn by date from tomes, gold, a Rare item,
  an Uncommon item or set (weapon for the hero you pick), each once a day;
  2 single soul stone offers (see Soul stones);
  plus bag space.
- Daily: 3 goals a day from a pool (wins, boss wins, 3-star wins, sweeps,
  upgrades, enhances, scraps), 10-15 gems each, 20 gems and a tome for all
  three. Login track of 7 days (gold, gems, tomes, soul stones; day 7 is the
  biggest), one claim a day, then it repeats.

## Team Level and Stamina (data/team.json, engine/team.py)

- Team Level is the account level, shown as the Team bar on the Campaign
  screen (tap it for details, refills and unlocks). Heroes can never be a
  higher level than the Team Level (nor past the story cap: 10 in World 1,
  30 in World 2). New heroes always join at level 1, and get no EXP from the battle
  they join after. A hero held back by the Team Level keeps earning EXP
  until one short of the next level (the bar fills and the card says to
  raise the Team Level), then levels as soon as the team does; at the
  story cap EXP stops.
- Team EXP comes only from Stamina spent on campaign stages (1 per Stamina)
  and daily goals (10 per goal, 30 for all three). To the next level:
  5 x sqrt(level) (5 at 1, 15 at 9, 27 at 29); max level 70. Each Team
  Level gained gives 10 Stamina.
- Stamina: max 50 + 2 x Team Level, +1 every 5 minutes. A win costs 6 in
  World 1 and 10 in World 2, a sweep the same; a defeat costs 1; retreat is
  free. Refill: +60 for 30 gems, 5 times a day. Arena fights cost none.
- Unlocks: Arena at 10; Crusade 30, Guilds 32, Grand Arena 60 are listed as
  coming later.
- Pacing (simulated: win each stage twice, more until the party is within a
  level of the recommended level): the team stays 1-2 levels ahead of the
  heroes, reaching about 10 at the end of World 1 (Arena) and 29 at the
  end of World 2; about 520 Stamina for both worlds, so a few days of
  play at the refill rate. Older saves start at their highest hero's level
  with full Stamina.
- Balance report note: tools/balance_report.py still puts every hero at the
  stage's level. Since new heroes join at level 1, the starter recruited
  after 1-9 and Tamsin (after 2-2) need levelling (resting heroes earn 50%
  EXP) before they match it.

## Arena (data/arena.json, engine/arena.py)

- Opens at Team Level 10. Tab: Arena. 5 free fights a day, then 20 gems each.
- Three rival teams at a time, one per difficulty: Weaker (0.88 x your
  party power), Even (0.97) and Stronger (1.05). A rival team has as many
  heroes as your party, drawn from all 8 heroes, at your party's average
  level; their core stats are scaled so the team's power hits the target.
  Rival heroes use their real abilities and traits and make the same
  choices Auto makes for yours (combat.py _Mirror). New rivals after every
  fight, or free on request. Retreat uses up the fight with no points.
- Win: 15 / 20 / 30 Arena Points and +8 / +12 / +18 rating. Loss: 5 points,
  -6 rating. Rating starts at 1,000; tiers Bronze, Silver 1,100, Gold
  1,250, Platinum 1,450, Diamond 1,700.
- Measured on Auto (40 fights each, five level 12 heroes): no gear about
  90% / 55% / 27% wins against Weaker / Even / Stronger; with a full
  Uncommon set at level 24 about 100% / 85% / 57%. Playing by hand does
  better.
- Arena shop (Arena Points): a Rare item 120, an Epic item 500, a Rare gear
  set 700 (weapon for a hero you pick, at your strongest hero's level); a
  5-stone pack for each of your Rare or better heroes, once a day each,
  Rare 250, Epic 400, Legendary 600. About 100 points a day from 5 fights.

## Battle recorder (engine/recorder.py)

- The battle screen feeds every event to a BattleRecorder; at the end the
  record is appended to battle_log.jsonl beside the saves (newest 300).
- Setup: stage, mode (campaign or Arena and the rival), Auto and speed,
  Team Level, build tag (engine/version.py: version + a hash of data/),
  state before the fight (Stamina, gold, gems, Team EXP), best stars before,
  attempt number on the stage and minutes since the last battle; each
  hero's level, stars, power, gear, ability levels and real stats; foes by
  wave, incl. summons.
- Outcome: result, stars, rounds, hero turns, wave start rounds; the
  closest call (lowest HP% any surviving hero reached, and when); on a
  defeat the wave and round lost on, foes left and their HP% (the boss's
  too).
- Per unit: dealt (with overkill), taken, healing done (with overheal),
  shield absorbed, crits, misses, parries, turns, round fallen, lowest HP%,
  HP left; per ability uses, average damage, crits and turns it was ready
  but unused; debuffs landed/tried by kind, resisted, turns lost asleep,
  status uptime (hero turns started with each status); share of foe hits
  taken; how often a taunted foe hit its taunter.
- Boss telegraphs: who braced (guard, taunt, heal) and the damage that
  followed.
- Copy stats (results screen) and ? -> Battle log copy a text report (with
  an overview per stage when several battles are copied) to paste to
  Claude; tools/battle_log.py sums up a log file. Recording is a setting
  (on by default). Combat emits two log-only events for this: overheal and
  debuff_roll.

## Balance status (tools/balance_report.py, 60-80 fights per stage)

At recommended level, every stage clears 88% or more for every starter.
1-2's first two waves are level 1 (wave 3 stays level 2): it is the first
fight with a recruit who joins at level 1. With the starter at level 2 and
the recruit at 1 (Auto, 300 fights): Darric 100% wins / 67% 3 stars,
Ysolde 96% / 76%, Fenn 95% / 59%, Mira 100% / 99%. Before the change
Darric's party lost 6% and got 3 stars 47% of the time.
Phase 3 (hub, sweep, shop, daily) changed no fights; the World 2 report is
the same as below (88-100% clears).
Findings:

- Parties with Nell (Darric's, Ysolde's and Fenn's) now get 3 stars on most
  stages 80-100% of the time, after the Quick Bandage buffs and regeneration.
  World 1 may be on the easy side for them.
- Mira's party (with Garrick and Sable) gets 3 stars least often: about 50%
  on 1-5 and 1-7.
- Fenn's party is the slowest: boss fights take about 32 turns per hero
  against about 24 for the others.
- Regen (Nell's Quick Bandage) raised from 1-3% to 4-8% of max HP per
  tick, boosted by the healer's Healing Bonus: about 12-23 HP a tick on a
  level 6 Darric instead of 2-8. Clear rates unchanged; a few more 3-star
  wins for Nell's parties.
- Gear (balance_report.py's third argument dresses every hero in a full set):
  a full Uncommon set at the stage's level is worth about 2 levels. With it,
  every World 1 stage is 3 stars nearly every time at the recommended level,
  and fights are about 25% shorter. Two levels under, it still clears 95%+.
  Players gather gear gradually, so World 1 balance is left as it is; World
  2 is tuned assuming a mostly Uncommon set.
- World 2 (balance_report.py 8 0 uncommon 2; party = starter, both story
  recruits, each possible recruited starter, and Tamsin from 2-3 on, so five
  heroes) with a full Uncommon set at the recommended level: every stage
  92-100% clears, 3-star rates mostly 50-80% (lowest about 40-60% on 2-4,
  2-5 and 2-8). With five heroes, enemies on 2-3 to 2-9 are 1-4 levels above
  the recommended level (2-1 and 2-2, still four heroes, are not). With
  Common gear clears drop to 85-100%; without gear World 2 is close to
  impossible, so gear matters from here on. Rare gear makes it easy. The
  Knight (Garrick) falls most often, as the tank of three of the four starts.

## Roadmap

| # | Milestone | Status |
| --- | --- | --- |
| 1a | Starters, World 1, combat, recruits, stars, levels to 10, auto, save, balance report | Done |
| 1b | Gear: 7 slots, Common to Rare drops, equip screen | Done |
| 2 | World 2, levels to 30, abilities 3-4, traits 2-3, Tamsin, party screen | Done |
| 2b | Star rewards, currencies, ability levels, ascension, gear enhance | Done |
| 2c | Improvement plan phase 1: stage names, larger text, red dots, Auto after first clear, Speed 3x, Again, scrap for gold, bulk scrap, resting EXP | Done |
| 2d | Improvement plan phase 2: battle feel (hit effects, sound, turn order, ability cards, boss banners, telegraphs) | Done |
| 2e | Improvement plan phase 3: hub and tab bar, Heroes and Bag tabs, team power, stage panel, sweep, shop, daily goals, help | Done |
| 2g | Arena: rival hero teams, rating and tiers, Arena Points, Arena shop with gear and 5-stone packs | Done |
| 2h | Team Level (hero cap, unlocks) and Stamina; new heroes join at level 1 | Done |
| 2f | Improvement plan phase 4: content and art (World 2 backgrounds, hero and enemy portraits, ability and status icons, music) | Next |
| 3 | World 3, levels to 50, abilities 5-6, hero shards | |
| 4 | Summoning, Epic and Legendary heroes, gear sets | |
