"""Root Pythonista scene: holds the profile and switches screens."""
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
        self.profile = load_profile(self.save_path)
        self.screen = None
        self.show_title()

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

    def show_hero(self, hero_id):
        from .hero_card import HeroCardScreen
        self.switch_to(HeroCardScreen(self, hero_id))

    def show_gear(self, hero_id):
        from .gear_screen import GearScreen
        self.switch_to(GearScreen(self, hero_id))

    def start_stage(self, stage_id):
        from .battle_screen import BattleScreen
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
