# Ashen Frontier

A hero-collector RPG for [Pythonista](http://omz-software.com/pythonista/) on
iPad. Pick one of four Rare starters, clear worlds of stages for up to 3 stars,
and grow a party of up to 4 heroes.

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
  without rewards. **Auto** (plays for you) and **Speed 2x** unlock on a stage
  once you've cleared it with 3 stars.

| Your starter | Joins after 1-1 | Joins after 1-2 |
| --- | --- | --- |
| Darric (Gladiator, Tank) | Sable Korr (Mercenary, Striker) | Nell Hartley (Field Medic, Healer) |
| Ysolde (Fire Mage, Striker) | Garrick Dunmore (Knight, Tank) | Nell Hartley (Field Medic, Healer) |
| Fenn (Bard, Support) | Garrick Dunmore (Knight, Tank) | Nell Hartley (Field Medic, Healer) |
| Mira (Cleric, Healer) | Garrick Dunmore (Knight, Tank) | Sable Korr (Mercenary, Striker) |

Not yet: gear (next), abilities 3-6 and traits 2-5 (they unlock past level 10),
World 2.

## Hero art

Heroes with art show an animated sprite; the rest still use an emoji until
their sheet arrives. So far, Darric has:

- **Idle**: 30 frames played forward then backward, a ~4-second breathing
  loop (battle and cards)
- **Run**: 30 frames, a 1.25-second stride. He runs in from the left at the
  start of a stage; for Attack and Gladius Strike he runs to the enemy,
  strikes and runs back; when a wave is cleared he runs off the right edge
  and the next wave starts with him running in from the left
- **Attack**: 30 frames, a one-second sword strike. Played when he reaches
  the enemy for Attack (and for Gladius Strike until it has its own); the
  damage appears on frame 15, when the sword is fully extended Other animations come one at a time.

To add an animation (transparent background):

1. Put the sheet in `art/` and describe its layout in `tools/sprite_specs/`.
   For an even grid read left to right, top to bottom:
   `{"grid": [6, 5], "anims": [{"name": "idle", "frames": 30}]}`
   (see `darric_idle.json` and `darric_run.json`). Add `"add": true` to keep
   the hero's other animations, `"keep_y": true` for moves where the feet
   leave the ground, `"pin_feet_x": true` for moves with planted feet, and
   `"hit": "auto"` on an attack to find the frame where the blow lands.
   Every animation is 30 frames in a 6x5 grid.
2. Run `python tools/slice_sprites.py art/SHEET.png HERO tools/sprite_specs/SPEC.json`
   on a computer with Pillow, numpy and scipy. It writes the frames to
   `assets/heroes/HERO/`, keeping the artist's sway and pinning the feet to
   one baseline.
3. Point the hero at it in `data/heroes.json`, e.g.
   `"sprites": {"set": "darric", "idle": "idle"}`.

## Balance

```
python tools/balance_report.py          # every stage, every starter
python tools/balance_report.py 60 -2    # 60 fights per party, 2 levels under
```

## Tests

```
python -m unittest discover tests
```
