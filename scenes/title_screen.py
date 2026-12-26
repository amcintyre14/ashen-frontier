"""Main menu: Continue, New Game (with a confirmation if a save exists), Quit."""
from engine.data import load

from .game import Screen
from .widgets import (text_size, ACCENT, BAD, BTN, DIM, GOLD, PANEL, TEXT, Button,
                      label, rect)


class TitleScreen(Screen):
    def __init__(self, game):
        Screen.__init__(self, game)
        self.confirming = False

    def build(self):
        g = self.game
        w, h = g.size
        small = text_size(h)
        label('Ashen Frontier', (w / 2, h * 0.74), g, small + 40, ACCENT,
              bold=True)
        p = g.profile
        if p:
            hero = load('heroes')[p.starter]
            label('Saved game: {} · {} / {} stars'.format(
                hero['name'], p.total_stars(), 3 * _stage_count()),
                (w / 2, h * 0.64), g, small + 2, DIM)

        bw, bh, gap = 320, 64, 18
        y = h * 0.52
        if p:
            self.buttons.append(Button(g, 'Continue', (w / 2, y), (bw, bh),
                                       g.show_home, font_size=small + 8))
            y -= bh + gap
        self.buttons.append(Button(g, 'New Game', (w / 2, y), (bw, bh),
                                   self.new_game, font_size=small + 8))
        y -= bh + gap
        self.buttons.append(Button(g, 'Quit', (w / 2, y), (bw, bh), g.quit,
                                   font_size=small + 8))

        if self.confirming:
            self._confirm_box(small)

    def new_game(self):
        if self.game.profile is None:
            self.game.start_new_game()
        else:
            self.confirming = True
            self.game.rebuild()

    def _confirm_box(self, small):
        g = self.game
        w, h = g.size
        shade = rect((w / 2, h / 2), (w, h), '#000000', g)
        shade.alpha = 0.7
        rect((w / 2, h / 2), (560, 260), PANEL, g)
        label('Start a new game?', (w / 2, h / 2 + 80), g, small + 12, TEXT,
              bold=True)
        label('Your saved progress will be erased.', (w / 2, h / 2 + 36), g,
              small + 2, GOLD)
        # Only the two dialog buttons respond while it is open.
        self.buttons = [
            Button(g, 'Erase and start over', (w / 2 - 130, h / 2 - 60),
                   (240, 60), self.game.start_new_game, font_size=small + 3,
                   color=BAD),
            Button(g, 'Cancel', (w / 2 + 130, h / 2 - 60), (240, 60),
                   self.cancel, font_size=small + 3, color=BTN),
        ]

    def cancel(self):
        self.confirming = False
        self.game.rebuild()


def _stage_count():
    return sum(len(w['stages']) for w in load('campaign')['worlds'])
