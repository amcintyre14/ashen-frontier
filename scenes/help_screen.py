"""Help: what stars, stats, statuses and currencies mean."""
from engine.data import load

from .game import Screen
from .hub import tab_bar
from .widgets import DIM, GOLD, TEXT, label, paragraph, text_size

SECTIONS = [
    ('Stars', 'Win with no hero falling for 3 stars, one fall for 2, more '
     'for 1. New stars pay gold, and each world has Star Rewards chests at '
     '9, 18 and 27 stars. A 3-star stage can be swept for its rewards.'),
    ('Hero stars', 'Heroes start with stars by rarity: Common 1, Uncommon '
     '2, Rare 3, Epic 4, Legendary 5. They promote up to 5 with their own '
     'soul stones and gold: 20 stones for 2 stars, 50 for 3, 100 for 4 and '
     '150 for 5. Each star from promotion adds 6% to core stats. Boss stages drop '
     'a stone for one hero each (shown before the fight); chests and the login '
     'track give stones for a hero you pick; the shop sells single stones.'),
    ('Power', 'A number for how strong a hero is, from stats, gear, stars and '
     'ability levels. Stages show your party power against the power '
     'recommended: green is ready, yellow is close, red is risky.'),
    ('Turns', 'Faster units (SPD) act first; the bar under the battle title '
     'shows who is next. Abilities have cooldowns; Attack is always ready.'),
    ('Taunt', 'Enemies must attack a Taunting hero. Tanks taunt to protect '
     'the rest of the party.'),
    ('Statuses', 'BURN, POISON and BLEED hurt every turn. SLEEP skips a '
     'turn (damage wakes). ATK-, DEF-, RES-, SPD- weaken; ATK+, DEF+, SPD+, '
     'EVA+ strengthen; REGEN heals each turn; CHARGING means a boss attack is '
     'coming next turn. The number is turns left.'),
    ('Currencies', 'Gold pays for upgrades, enhancing and the shop. Ability '
     'tomes level abilities. Gems buy shop '
     'offers, extra sweeps and bag space, and will summon heroes later.'),
    ('Team Level', 'Your account level (the Team bar on the Campaign '
     'screen). Heroes can never pass it. It rises only from Stamina spent on '
     'stages (1 Team EXP per Stamina) and daily goals. Stamina refills 1 '
     'every 5 minutes; stages cost 6 in World 1 and 10 in World 2, a defeat '
     '1. Opens the Arena at 10; Crusade (30), Guilds (32) and Grand Arena '
     '(60) are coming later.'),
    ('Arena', 'Opens at Team Level 10. Pick one of three rival hero teams (weaker, '
     'even or stronger than you) and win Arena Points and rating; 5 free '
     'fights a day, then gems. Points buy gear and 5-stone packs for Rare '
     'and better heroes. Ranks: Bronze, Silver, Gold, Platinum, Diamond.'),
    ('Daily', 'Three goals each day pay gems, plus a bonus for all three, '
     'and a 7-day login track. Both are on the Rewards tab.'),
]


class HelpScreen(Screen):
    def build(self):
        g = self.game
        w, h = g.size
        small = text_size(h)
        bar = tab_bar(self, None)
        label('How it works', (40, h - 44), g, small + 14, TEXT, bold=True,
              anchor=(0, 0.5))
        cols = 2
        colw = (w - 100) / cols
        y = [h - 96] * cols
        for i, (title, text) in enumerate(SECTIONS):
            c = 0 if y[0] >= y[1] else 1
            x = 40 + c * (colw + 20)
            label(title, (x, y[c]), g, small + 3, GOLD, bold=True,
                  anchor=(0, 0.5))
            y[c] = paragraph(text, x, y[c] - small * 1.8, colw, g, small,
                             TEXT) - small * 1.2
