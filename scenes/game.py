"""Root Pythonista scene: holds the profile and switches screens."""
import json
import os

from scene import Scene

from engine.campaign import Profile, load_profile, save_profile

from .widgets import BG

DEFAULT_SAVE = os.path.join(os.path.expanduser('~/Documents'),
                            'ashen_frontier_saves', 'save1.json')


class Screen:
    """Base class: a screen builds nodes onto the game scene."""

    def __init__(self, game):
        self.game = game
        self.buttons = []
        self.animators = []     # idle loops on hero portraits

    def build(self):
        pass

    def update(self, dt):
        for a in self.animators:
            a.update(dt)

    def figure(self, parent, hero_id, feet, height):
        """Draw a hero (animated sprite, or emoji if no art yet)."""
        from .sprites import hero_figure
        node, anim = hero_figure(parent, hero_id, feet, height)
        if anim:
            self.animators.append(anim)
        return node

    def touch(self, p):
        for b in list(self.buttons):
            if b.contains(p):
                b.press()
                return True
        return False


class GameScene(Scene):
    save_path = DEFAULT_SAVE     # tests point this elsewhere

    def setup(self):
        self.background_color = BG
        self.auto = False
        self.speed = 1               # battle speed 1x, 2x or 3x
        self.sound = True
        self.load_settings()
        self.profile = load_profile(self.save_path)
        self.screen = None
        self.show_title()

    # ------------------------------------------------------------ settings
    @property
    def settings_path(self):
        return os.path.join(os.path.dirname(self.save_path), 'settings.json')

    def load_settings(self):
        """Sound, Auto and battle speed, kept between sessions (next to the
        saves, not in them)."""
        from . import sounds
        try:
            with open(self.settings_path) as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        self.sound = bool(d.get('sound', True))
        self.auto = bool(d.get('auto', False))
        self.speed = d.get('speed', 1) if d.get('speed') in (1, 2, 3) else 1
        self.record = bool(d.get('record', True))   # battle recorder
        sounds.enabled = self.sound

    def save_settings(self):
        from . import sounds
        sounds.enabled = self.sound
        try:
            folder = os.path.dirname(self.settings_path)
            if folder and not os.path.isdir(folder):
                os.makedirs(folder)
            with open(self.settings_path, 'w') as f:
                json.dump({'sound': self.sound, 'auto': self.auto,
                           'speed': self.speed,
                           'record': getattr(self, 'record', True)}, f)
        except OSError:
            pass

    # ------------------------------------------------------------ recorder
    @property
    def log_path(self):
        """The battle log: one JSON line per battle, beside the saves."""
        return os.path.join(os.path.dirname(self.save_path),
                            'battle_log.jsonl')

    def record_battle(self, record):
        from engine.recorder import append_record
        if not getattr(self, 'record', True):
            return
        try:
            folder = os.path.dirname(self.log_path)
            if folder and not os.path.isdir(folder):
                os.makedirs(folder)
            append_record(self.log_path, record)
        except OSError as e:
            print('Could not write the battle log:', e)

    def battle_records(self):
        from engine.recorder import read_records
        return read_records(self.log_path)

    def toggle_record(self):
        self.record = not getattr(self, 'record', True)
        self.save_settings()

    def clear_log(self):
        try:
            os.remove(self.log_path)
        except OSError:
            pass

    @staticmethod
    def copy_text(text):
        """Put text on the iPad clipboard (Pythonista's clipboard module).
        Returns False where there is no clipboard."""
        try:
            import clipboard
        except ImportError:
            return False
        clipboard.set(text)
        return True

    def copy_records(self, records):
        """Copy a report of these battles; returns a note for the screen."""
        from engine.recorder import overview_text, report_text
        if not records:
            return 'No battles recorded yet.'
        text = report_text(records)
        if len(records) > 1:
            text = overview_text(records) + '\n\n' + text
        if self.copy_text(text):
            return 'Copied {} battle{} - paste it to Claude.'.format(
                len(records), '' if len(records) == 1 else 's')
        return 'No clipboard here; the log is in {}'.format(self.log_path)

    def toggle_sound(self):
        self.sound = not self.sound
        self.save_settings()

    # ------------------------------------------------------------ screens
    def switch_to(self, screen):
        self.screen = screen
        self.rebuild()

    def rebuild(self):
        for n in list(self.children):
            n.remove_from_parent()
        if self.screen:
            self.screen.buttons = []
            self.screen.animators = []
            self.screen.build()

    def show_title(self):
        from .title_screen import TitleScreen
        self.switch_to(TitleScreen(self))

    def start_new_game(self):
        """Forget the current game. The old save is replaced as soon as a
        starter is chosen."""
        self.profile = None
        self.auto = False
        self.speed = 1               # battle speed 1x, 2x or 3x
        self.show_starter_select()

    def quit(self):
        """Close the game, the same as Pythonista's X button."""
        if self.profile:
            self.save()
        view = getattr(self, 'view', None)
        if view is not None:
            view.close()

    def show_starter_select(self):
        from .select_screens import StarterScreen
        self.switch_to(StarterScreen(self))

    def choose_starter(self, hero_id):
        self.profile = Profile(hero_id)
        self.save()
        self.show_home()

    def show_home(self):
        self.hero_back = None
        if self.profile.pending_join:
            from .select_screens import JoinScreen
            self.switch_to(JoinScreen(self))
        elif self.profile.pending_recruit and self.profile.recruit_options():
            from .select_screens import RecruitScreen
            self.switch_to(RecruitScreen(self))
        else:
            from .world_screen import WorldScreen
            self.switch_to(WorldScreen(self))

    def show_rewards(self):
        from .rewards_screen import StarRewardsScreen
        self.switch_to(StarRewardsScreen(self))

    def show_upgrades(self, hero_id):
        from .upgrade_screen import UpgradeScreen
        self.switch_to(UpgradeScreen(self, hero_id))

    def show_party(self):
        from .party_screen import PartyScreen
        self.switch_to(PartyScreen(self))

    def show_world(self, index):
        self.world_view = index
        self.show_home()

    def show_hero(self, hero_id, back=None):
        """A hero's card. back names the tab to return to ('heroes'), or
        None for the campaign; it is kept while you visit gear and
        upgrades."""
        from .hero_card import HeroCardScreen
        if back is not None or not getattr(self, 'hero_back', None):
            self.hero_back = back or 'home'
        self.switch_to(HeroCardScreen(self, hero_id))

    def leave_hero(self):
        back, self.hero_back = getattr(self, 'hero_back', 'home'), None
        (self.show_heroes if back == 'heroes' else self.show_home)()

    def show_heroes(self):
        from .heroes_screen import HeroesScreen
        self.hero_back = None
        self.switch_to(HeroesScreen(self))

    def show_bag(self):
        from .bag_screen import BagScreen
        self.switch_to(BagScreen(self))

    def show_shop(self):
        from .shop_screen import ShopScreen
        self.switch_to(ShopScreen(self))

    def show_arena(self):
        from .arena_screen import ArenaScreen
        self.switch_to(ArenaScreen(self))

    def start_arena(self, index):
        from .battle_screen import BattleScreen
        battle = self.profile.start_arena(index)
        if battle is None:
            return
        self.save()
        self.switch_to(BattleScreen(self, 'arena', battle))

    def show_help(self):
        from .help_screen import HelpScreen
        self.switch_to(HelpScreen(self))

    def show_gear(self, hero_id):
        from .gear_screen import GearScreen
        self.switch_to(GearScreen(self, hero_id))

    def start_stage(self, stage_id):
        from .battle_screen import BattleScreen
        if not self.profile.can_start_stage(stage_id):
            return                   # the stage panel says why
        battle = self.profile.start_battle(stage_id)
        self.switch_to(BattleScreen(self, stage_id, battle))

    def recruit(self, hero_id):
        self.profile.recruit(hero_id)
        self.save()
        self.show_home()

    def save(self):
        try:
            save_profile(self.profile, self.save_path)
        except OSError as e:
            print('Could not save:', e)

    # ------------------------------------------------------------ hooks
    def did_change_size(self):
        if getattr(self, 'screen', None):
            self.rebuild()

    def update(self):
        if self.screen:
            self.screen.update(self.dt)

    def touch_began(self, touch):
        if self.screen:
            self.screen.touch((touch.location.x, touch.location.y))
