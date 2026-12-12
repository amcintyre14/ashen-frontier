# Notes for Claude

- Target: Pythonista 3 on iPad, landscape. Python 3.10, standard library plus
  Pythonista's `scene`/`ui` only.
- `engine/` must never import Pythonista modules; screens go in `scenes/`;
  tunable numbers go in `data/*.json` or named constants at the top of a
  module.
- Heroes have their own names. Class (Gladiator, Fire Mage, Bard, Cleric...)
  is a description on the card, never the hero's name.
- Rarity order, lowest first: Common (grey), Uncommon (green), Rare (blue),
  Epic (purple), Legendary (gold).
- Every stage has 3 waves. Stars: 0 falls = 3, 1 = 2, 2+ = 1.
- Before committing: `python -m unittest discover tests` and, after any
  balance change, `python tools/balance_report.py`. Update the balance status
  and roadmap in DESIGN.md.
- Names of heroes, places, monsters, abilities and traits must be original,
  not taken from Final Fantasy.
- Hero art: source sheets in `art/`, sliced frames in `assets/heroes/<set>/`
  via `tools/slice_sprites.py`, and a `sprites` entry per hero in
  `data/heroes.json`. Heroes without one fall back to their emoji.
- ChatGPT art prompts: generic masters in `docs/master_prompts.md`. When the
  user pastes one and names a hero, fill every [SLOT] from the hero's data
  and the standards there (women always get the standard BODY block); leave
  all other text unchanged.
- Saves live in Pythonista's `~/Documents/ashen_frontier_saves/`, never in the repo.
