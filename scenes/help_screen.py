"""Help: what stars, stats, statuses and currencies mean."""
from engine.data import load

from .game import Screen
from .hub import tab_bar
from .widgets import (ACCENT, DIM, GOLD, GOOD, PANEL, TEXT, Button, label,
                      paragraph, rect, text_size)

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
    def __init__(self, game):
        Screen.__init__(self, game)
        self.note = ''
        self.confirm_clear = False
        self.mode = 'help'          # help | log

    def copy(self, n):
        records = self.game.battle_records()
        self.note = self.game.copy_records(records[-n:] if n else records)
        self.confirm_clear = False
        self.game.rebuild()

    def toggle(self):
        self.game.toggle_record()
        self.game.rebuild()

    def clear(self):
        if self.confirm_clear:
            self.game.clear_log()
            self.note = 'Battle log cleared.'
            self.confirm_clear = False
        else:
            self.confirm_clear = True
        self.game.rebuild()

    def log_panel(self, small, bar):
        """Battle log: copy recorded battles to paste to Claude, and a
        preview of the last one."""
        from engine.recorder import report_text
        g = self.game
        w, h = g.size
        records = g.battle_records()
        on = getattr(g, 'record', True)
        top = h - 96
        paragraph('Every battle you play is recorded: turns, damage dealt '
                  'and taken, healing, crits, misses, abilities used, who '
                  'fell and when, your party and gear. Copy the battles and '
                  'paste them to Claude to help balance the game. {} '
                  'battle{} recorded{}.'.format(
                      len(records), '' if len(records) == 1 else 's',
                      '' if on else ' (recording is off)'),
                  40, top, w - 80, g, small, TEXT)
        specs = [('Copy last battle', lambda: self.copy(1), bool(records)),
                 ('Copy last 10', lambda: self.copy(10), len(records) > 1),
                 ('Copy all ({})'.format(len(records)), lambda: self.copy(0),
                  len(records) > 1),
                 ('Recording: ' + ('On' if on else 'Off'), self.toggle, True),
                 ('Sure? Clear' if self.confirm_clear else 'Clear log',
                  self.clear, bool(records))]
        by = top - small * 5.2
        bw = (w - 80 - 10 * (len(specs) - 1)) / len(specs)
        for i, (text, cb, ok) in enumerate(specs):
            self.buttons.append(Button(
                g, text, (40 + bw / 2 + i * (bw + 10), by), (bw, 46),
                cb, enabled=ok, font_size=small,
                color=(ACCENT if i == 0 and ok else
                       '#6a2f2f' if text.startswith('Sure') else None)))
        y = by - 44
        if self.note:
            label(self.note, (w / 2, y + 8), g, small, GOOD)
        y -= 24
        if not records:
            return
        rect((w / 2, (y + bar + 10) / 2), (w - 60, y - bar - 10), PANEL, g)
        label('Last battle (what gets copied):', (46, y - 18), g, small,
              GOLD, anchor=(0, 0.5))
        lines = report_text(records[-1:]).splitlines()[2:]
        size = small - 3
        ly = y - 18 - small * 1.6
        for line in lines:
            if ly < bar + 20:
                break
            label(line[:150], (46, ly), g, size, DIM if line.startswith(
                ' ') else TEXT, anchor=(0, 0.5))
            ly -= size * 1.45

    def set_mode(self, mode):
        self.mode = mode
        self.note = ''
        self.confirm_clear = False
        self.game.rebuild()

    def build(self):
        g = self.game
        w, h = g.size
        small = text_size(h)
        bar = tab_bar(self, None)
        mode = getattr(self, 'mode', 'help')
        for i, (m, text) in enumerate((('help', 'How it works'),
                                       ('log', 'Battle log'))):
            self.buttons.append(Button(
                g, text, (130 + i * 230, h - 44), (220, 48),
                lambda m=m: self.set_mode(m), font_size=small + 3,
                color=ACCENT if m == mode else None))
        if mode == 'log':
            self.log_panel(small, bar)
            return
        cols = 2
        colw = (w - 100) / cols
        y = [h - 96] * cols
        for i, (title, text) in enumerate(SECTIONS):
            c = 0 if y[0] >= y[1] else 1
            x = 40 + c * (colw + 20)
            label(title, (x, y[c]), g, small + 3, GOLD, bold=True,
                  anchor=(0, 0.5))
            y[c] = paragraph(text, x, y[c] - small * 1.8, colw, g,
                             small - 1, TEXT) - small * 1.0
