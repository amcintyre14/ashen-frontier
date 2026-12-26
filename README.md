# Ashen Frontier

A hero-collector RPG for [Pythonista](http://omz-software.com/pythonista/) on
iPad. Pick one of four Rare starters, clear worlds of stages for up to 3 stars,
and grow a party of up to 5 heroes.

The full game plan lives in the Claude doc "Hero collector game plan";
[DESIGN.md](DESIGN.md) summarizes what is built.

## Run it on iPad

1. In **Working Copy**, clone or pull this repo.
2. In **Pythonista**, open the file browser and, under **External Files**, tap
   **Open…** and pick this folder from Working Copy.
3. Open `main.py` and tap **Run**, with the iPad in landscape.

The game opens on a main menu: **Continue**, **New Game** (asks before
erasing your save) and **Quit**. The **Menu** button on the world map brings
you back to it. Progress saves after every battle to
`Documents/ashen_frontier_saves/save1.json` in Pythonista.

## What's playable (Milestone 1, first slice)

- **Choose a starter:** Darric (Gladiator, Tank), Ysolde (Fire Mage, Striker),
  Fenn (Bard, Support) or Mira (Cleric, Healer). All Rare.
- **World 1, Mossgate Wilds:** 9 stages of 3 waves each. Bosses on 1-3 and
  1-6, a mega boss on 1-9. Recommended levels 1 to 10.
- **Story recruits:** two Common heroes join automatically, one after 1-1 and
  one after 1-2. Who joins depends on your starter (see below). After 1-9,
  choose one of the starters you didn't pick.
- **Stars:** 3 if no one falls, 2 if one falls, 1 if two or more fall.
- **Levels 1 to 10:** ability 1 at level 1, trait 1 at level 5, ability 2 at
  level 10. Tap any hero on the world screen for their full character card.
- **Battle:** tap an ability, then a target. Every hero also has a normal
  **Attack** for turns when their abilities are on cooldown. **Retreat** leaves
  without rewards. **Auto** (plays for you) and **Speed** (1x, 2x, 3x) unlock
  on a stage once you've cleared it. **Again** on the results screen replays
  the stage. **Sound** turns effects on or off; the bar under the title shows
  who acts next, and bosses warn you a turn before their biggest attacks.

| Your starter | Joins after 1-1 | Joins after 1-2 |
| --- | --- | --- |
| Darric (Gladiator, Tank) | Sable Korr (Mercenary, Striker) | Nell Hartley (Field Medic, Healer) |
| Ysolde (Fire Mage, Striker) | Garrick Dunmore (Knight, Tank) | Nell Hartley (Field Medic, Healer) |
| Fenn (Bard, Support) | Garrick Dunmore (Knight, Tank) | Nell Hartley (Field Medic, Healer) |
| Mira (Cleric, Healer) | Garrick Dunmore (Knight, Tank) | Sable Korr (Mercenary, Striker) |

After 1-9, World 2 (the Ashen Reach) opens: stages 2-1 to 2-9, levels up to
30, and each hero's abilities 3-4 and traits 2-3. Tamsin Reed (Alchemist,
Support) joins after 2-2, making a party of five; tap **Party** on the world
screen to choose which
five heroes fight. Gear matters from World 2 on.

**Stars pay out.** Every new star on a stage earns gold, and each world has
Star Rewards chests at 9, 18 and 27 stars (gold, gems, soul stones, ability
tomes, and full gear sets up to Epic). Spend them on a hero's **Upgrades**
screen (ability levels with tomes, and promotion up to 5 stars with that
hero's own soul stones: 20, 50, 100 and 150 per step; heroes start with 1 to
5 stars by rarity, Common 1 to Legendary 5) and on
**Enhance** for equipped gear.

**The hub.** A tab bar along the bottom: **Campaign** (the world map),
**Heroes** (everyone you own, with power), **Bag** (all gear: filter, sort,
lock, scrap), **Shop** (daily offers for gold or gems, plus bag space),
**Rewards** (Star Rewards, three daily goals and a 7-day login track) and
**?** (how stars, power, statuses and currencies work). Tap a stage to see
its foes and rewards before you fight. Each stage shows the power it asks
for: green means your party is ready, yellow close, red risky. Stages with
3 stars can be **swept**: instant win rewards, 10 free sweeps a day, then 5
gems each. All these numbers are in `data/hub.json`.

**Team Level and Stamina.** The Team bar on the Campaign screen shows your
Team Level and Stamina. Heroes can never be a higher level than your Team
Level, and new heroes join at level 1. Team EXP comes only from Stamina
spent on stages (6 per World 1 stage, 10 in World 2; 1 for a defeat) and
daily goals. Stamina refills 1 every 5 minutes, or 60 for 30 gems (5 times
a day). Team Level 10 opens the Arena; Crusade (30), Guilds (32) and Grand
Arena (60) are coming later. Numbers in `data/team.json`.

**Battle log (for balancing).** Every battle you play is recorded: rounds
and turns, damage dealt (and overkill) and taken, healing (and overheal),
shields, crits, misses, each ability's uses, average damage and turns left
unused, debuffs landed and resisted, status uptime, who enemies hit and
whether taunts held, boss telegraphs and whether you braced, the closest
call and how close a defeat was, your party (levels, stars, power, real
stats, gear), the state before the fight (Stamina, gold, attempt number)
and the rewards, tagged with the game version. Tap **Copy stats** on the results screen, or
open **? → Battle log** to copy the last battle, the last 10 or all of them,
then paste the text to Claude. Recording can be turned off there. The log
is `battle_log.jsonl` beside your saves (newest 300 battles), and
`python tools/battle_log.py battle_log.jsonl` sums one up.

**The Arena** opens at Team Level 10. Pick one of three rival teams of heroes
(weaker, even or stronger than your party) and fight for Arena Points and
rating, climbing from Bronze to Diamond. 5 free fights a day, then 20 gems
each. Arena Points buy Rare and Epic gear and 5-stone packs for your Rare
and better heroes. Numbers in `data/arena.json`.

Not yet: abilities 5-6 and traits 4-5 (levels 35-50), World 3.

## Hero art

Heroes with art show animated sprites; the rest use an emoji until their art
arrives. No hero has animations right now: they are being redone from a
consistent template.

- **From a video (preferred):** a 2-3 second clip of the hero on a flat
  background (green screen, or magenta for heroes who wear green) with a
  still camera and space above the head gives much smoother frames than a generated
  sheet. Keep it as `art/<hero>_<anim>.mp4`, run
  `python tools/video_to_sheet.py art/<hero>_<anim>.mp4 art/<hero>_<anim>.png`
  (needs ffmpeg and OpenCV; it also paints over specks of screen colour on
  the hero; add `--protect` if the hero wears the screen colour), then slice that sheet as usual. No
  `clear_below` is needed in the spec.
- **Stage backgrounds:** prompts in `docs/background_prompts.md`. Keep the
  original as `art/backgrounds/<stage>.jpg` and a game copy (JPEG, quality
  85) at `assets/backgrounds/<stage>.jpg`. The battle screen fills the screen
  with it under a dark veil set per stage in `data/backgrounds.json`
  (stronger on bright scenes); stages without art keep the plain colour.
- **Portraits:** square character art shown on the hero's profile. Keep the
  original in `art/<hero>_portrait.jpg`, put a 512x512 copy at
  `assets/heroes/<hero>/portrait.jpg` and add `"portrait": "<hero>/portrait.jpg"`
  to the hero in `data/heroes.json`. Without one, the profile shows the
  animated figure (emoji). The portrait also fills the hero's soul stone
  badge. Darric's portrait is saved in `assets/heroes/darric/` but switched
  off until every hero has one; add his `portrait` line back to turn it on.
- **Requesting sheets:** use `docs/master_prompts.md` (one template
  for every animation: 30 frames, 6x5 grid, transparent, same scale).
- **Adding a sheet:** put it in `art/`, write a spec in `tools/sprite_specs/`
  (see `EXAMPLE.json`), and run
  `python tools/slice_sprites.py art/SHEET.png HERO tools/sprite_specs/SPEC.json`
  on a computer with Pillow, numpy and scipy. Spec options: `"add": true`
  keeps the hero's other animations; `"keep_y": true` for moves where the
  feet leave the ground; `"pin_feet_x": true` for planted feet;
  `"mode": "pingpong"` plays a loop forward then back; `"hit": "auto"`
  finds the frame where an attack lands.
- **Using it in the game:** add a `sprites` entry to the hero in
  `data/heroes.json`, e.g.
  `{"set": "darric", "idle": "idle", "enter": "run", "melee": true,
  "scale": 0.85, "abilities": {"attack": "attack"}}`. With `enter` set the
  hero runs in each wave and runs off between waves; with `melee` they run
  to the enemy for physical single-target moves.

## Balance

```
python tools/balance_report.py          # every stage, every starter
python tools/balance_report.py 60 -2    # 60 fights per party, 2 levels under
```

## Tests

```
python -m unittest discover tests
```
