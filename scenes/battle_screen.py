"""The battle screen, landscape iPad.

  +--------------------------------------------------------------+
  | Stage 1-3 · Wave 2/3                    [Retreat][Auto][1x]   |
  |   heroes (up to 5)                 enemies (up to 4)          |
  +-------------------------+------------------------------------+
  | battle log              | whose turn + ability buttons        |
  +-------------------------+------------------------------------+
"""
from scene import Action, Node

from engine.auto import choose
from engine.data import load
from engine.units import short_name

from .game import Screen
from . import sounds
from .sprites import (RUN_IN_DISTANCE, hero_figure, stage_background,
                      stone_count)

RUN_SPEED = 520           # points per second when a hero runs on screen
RUN_ANIM_SPEED = 2.2      # run cycle plays faster to match that pace
STRIKE_TIME = 0.4         # pause at the enemy for the blow to land
EXIT_MARGIN = 140         # how far past the screen edge heroes run off
from .widgets import (text_size, ACCENT, BAD, BTN, DIM, GOLD, GOOD, PANEL, PANEL_HI,
                      SHIELD, TEXT, Bar, Button, hp_color, label, paragraph,
                      rect,
                      stars_text)

STEP_DELAY = 0.6          # seconds between actions at 1x
SPEED_FACTORS = {1: 1.0, 2: 0.4, 3: 0.25}   # delay multiplier per speed
ORDER_SHOWN = 7           # units in the turn-order bar
FLASH_ALPHA = 0.45        # white flash on a unit that is hit
SHAKE = 9                 # screen shake on crits and boss hits (points)
BANNER_TIME = 2.2         # seconds a boss intro holds the fight
DMG_SIZE, CRIT_SIZE = 32, 46   # floating damage number sizes
LOG_LINES = 6
LOOT_LINES = 4            # loot names listed on the results screen
HIT_GAP = 0.22            # seconds between the hits of a multi-hit move
HIT_SPREAD = 26           # each later hit's number floats a little further right
ROW_ACTIVE = '#4a3a24'
ROW_TARGET = '#2f4a35'

FLOAT_COLORS = {'phys': TEXT, 'magic': '#8fc4ff', 'crit': GOLD,
                'burn': '#ff9a5c', 'poison': '#b48cff', 'counter': ACCENT,
                'heal': '#7ee08a', 'bleed': '#e05a5a'}

STATUS_WORDS = {'taunt': 'TAUNT', 'burn': 'BURN', 'poison': 'POISON',
                'slow': 'SLOW', 'parry': 'PARRY', 'valor': 'ATK+',
                'valor_mag': 'MAG+', 'braced': 'DEF+', 'courage': 'DEF+',
                'courage_res': 'RES+', 'regen': 'REGEN', 'stand_firm': 'DEF+',
                'sleep': 'SLEEP', 'bleed': 'BLEED', 'fire_shield': 'FIRE',
                'evasive': 'EVA+', 'rally': 'ATK+', 'rally_def': 'DEF+',
                'shield_wall': 'DEF+', 'stim': 'ATK+', 'stim_mag': 'MAG+',
                'stim_spd': 'SPD+', 'weaken': 'ATK-', 'sunder': 'DEF-',
                'scorch': 'RES-', 'charging': 'CHARGING!', 'tonic': 'SPD+',
                'weaken_mag': 'MAG-'}


def boss_in_middle(units):
    """Display order with any boss in the centre of the line."""
    bosses = [u for u in units if u.boss]
    if not bosses:
        return list(units)
    others = [u for u in units if not u.boss]
    middle = len(others) // 2
    return others[:middle] + bosses + others[middle:]


LOG_ONLY_EVENTS = ('overheal', 'debuff_roll')


def level_lines(levels):
    """Results lines for heroes who levelled: heroes who only reached the
    same level share a line; anyone who learned something gets their own.
    Returns [(text, learned)]."""
    top = {}
    for hid, lv, unlocks in levels:          # each hero's highest level
        top.setdefault(hid, [lv, []])
        top[hid][0] = max(top[hid][0], lv)
        top[hid][1] += unlocks
    same, out = {}, []
    for hid, (lv, unlocks) in top.items():
        if unlocks:
            out.append(('{} reached level {}: learned {}'.format(
                short_name(hid), lv, ', '.join(unlocks)), True))
        else:
            same.setdefault(lv, []).append(short_name(hid))
    for lv, names in sorted(same.items()):
        out.append(('{} reached level {}'.format(', '.join(names), lv), False))
    return out


class BattleScreen(Screen):
    def __init__(self, game, stage_id, battle):
        Screen.__init__(self, game)
        self.stage_id = stage_id
        self.battle = battle
        self.mode = 'idle'           # idle | target
        self.pending = None          # ability id waiting for a target
        self.timer = 0.0
        self.summary = None
        self.overlay = None
        self.clock = 0.0             # screen time, for the playback timeline
        self.timeline = []           # (due, seq, event) waiting to be shown
        self.seq = 0
        self.busy_until = 0.0        # no new turn before this time
        self.cursor = None           # when the current action's hits land
        self.arena = stage_id == 'arena'
        self.recorder = None         # battle stats for balancing
        self.record = None           # the finished record
        if getattr(game, 'record', True):
            from engine.recorder import BattleRecorder
            extra = None
            if self.arena:
                rival = game.profile.arena['rivals'][battle.arena_rival]
                extra = {'rival': rival['name'],
                         'difficulty': rival['difficulty']}
            self.recorder = BattleRecorder(
                battle, game.profile, stage_id,
                mode='arena' if self.arena else 'campaign',
                auto=game.auto, speed=game.speed, extra=extra)
        # Auto and Speed unlock once this stage has been cleared (the Arena
        # opens after 1-9, so they are always there).
        self.unlocked = self.arena or game.profile.stars.get(stage_id, 0) >= 1

    @property
    def auto_on(self):
        return self.unlocked and self.game.auto

    @property
    def fast_on(self):
        return self.unlocked and self.game.speed > 1

    def time_factor(self):
        return SPEED_FACTORS[self.game.speed] if self.unlocked else 1.0

    # ------------------------------------------------------------ layout
    def build(self):
        g = self.game
        w, h = g.size
        self.small = text_size(h)
        self.panel_h = h * 0.30
        ph = self.panel_h
        self.menu_key = None
        self.overlay = None
        stage_background(g, self.stage_id, (w, h))
        rect((w / 2, ph / 2), (w, ph), PANEL, g)

        self.title = label('', (24, h - 36), g, self.small + 6, TEXT,
                           bold=True, anchor=(0, 0.5))
        self.top_layer = Node(parent=g)
        self.make_top_buttons()

        self.unit_layer = Node(parent=g)
        self.animators = {}
        self.unit_nodes = {}
        self.build_units()

        self.log_labels = []
        for i in range(LOG_LINES):
            y = ph - 24 - i * (ph - 36) / LOG_LINES
            self.log_labels.append(label('', (18, y), g, self.small, DIM,
                                         anchor=(0, 0.5)))
        self.menu_layer = Node(parent=g)
        self.refresh()
        if self.summary is not None:
            self.show_result()

    def make_top_buttons(self):
        g = self.game
        w, h = g.size
        for n in list(self.top_layer.children):
            n.remove_from_parent()
        self.top_buttons = []
        s = self.small + 2
        if self.unlocked:
            specs = [('Retreat', self.retreat, BTN, True),
                     ('Auto: On' if g.auto else 'Auto: Off', self.toggle_auto,
                      ACCENT if g.auto else BTN, True),
                     ('Speed {}x'.format(g.speed), self.toggle_speed,
                      ACCENT if g.speed > 1 else BTN, True)]
        else:
            specs = [('Retreat', self.retreat, BTN, True),
                     ('Auto  🔒', self.toggle_auto, None, False),
                     ('Speed  🔒', self.toggle_speed, None, False)]
        specs.insert(0, ('Sound: On' if g.sound else 'Sound: Off',
                         self.toggle_sound, BTN, True))
        x = w - 24
        for text, cb, color, enabled in reversed(specs):
            bw = 130 if w >= 1100 else 118
            self.top_buttons.append(Button(self.top_layer, text,
                                           (x - bw / 2, h - 36), (bw, 44), cb,
                                           enabled=enabled, font_size=s,
                                           color=color))
            x -= bw + 10
        if not self.unlocked:
            label('Clear this stage once to unlock Auto and Speed',
                  (w - 24, h - 72), self.top_layer, self.small - 1, DIM,
                  anchor=(1, 0.5))

    def build_units(self, enemies_only=False):
        """Lay out unit blocks. enemies_only keeps the heroes (and their
        running animations) as they are, e.g. when a boss summons."""
        g = self.game
        w, h = g.size
        for uid, n in list(self.unit_nodes.items()):
            if enemies_only and n['unit'].is_hero:
                continue
            n['block'].remove_from_parent()
            del self.unit_nodes[uid]
            self.animators.pop(uid, None)
        field_top, field_bot = h - 104, self.panel_h + 10   # order bar above
        enemies = boss_in_middle(self.battle.enemies)
        sides = [(1, enemies, w * 0.72)]
        if not enemies_only:
            sides.insert(0, (0, self.battle.heroes, w * 0.25))
        for side, units, cx in sides:
            slots = max(4, len(units))
            row_h = (field_top - field_bot) / slots
            # Centre the group vertically so a middle unit is truly central.
            first = field_top - (field_top - field_bot
                                 - row_h * len(units)) / 2
            for i, u in enumerate(units):
                cy = first - row_h * (i + 0.5)
                self.unit_nodes[u.uid] = self._unit_block(u, cx, cy,
                                                          min(row_h - 8, 110))

    def _unit_block(self, u, cx, cy, bh):
        layer = Node(parent=self.unit_layer)
        bw = 330
        nodes = {'unit': u, 'center': (cx, cy), 'size': (bw, bh),
                 'block': layer, 'shown_hp': u.hp}
        nodes['bg'] = rect((cx, cy), (bw, bh), PANEL, layer)
        nodes['bg'].alpha = 0.0
        nodes['flash'] = rect((cx, cy), (bw, bh), '#ffffff', layer)
        nodes['flash'].alpha = 0.0
        nodes['flash'].z_position = 3
        icon_size = 52 if u.boss else 40
        anim = None
        if u.is_hero:
            # Two layers so movements can't add up into drift: the mover
            # only ever runs (absolute moves), the sprite inside it only
            # ever shakes and lunges (small moves that end back at 0, 0).
            mover = Node(position=(cx - bw / 2 + 18, cy - bh / 2 + 2),
                         parent=layer)
            node, anim = hero_figure(mover, u.source_id, (0, 0),
                                     min(bh + 24, 124))
            if anim is None:          # no art yet: keep the emoji
                mover.remove_from_parent()
        if anim:
            anim.sset.preload()       # no hitch the first time a move plays
            nodes['icon'] = node
            nodes['mover'] = mover
            nodes['home'] = tuple(mover.position)
            self.animators[u.uid] = anim
            if not u.alive:
                if anim.clip('fall'):
                    anim.pose_end('fall')
                else:
                    node.alpha = 0.25
        else:
            nodes['icon'] = label(u.icon, (cx - bw / 2 + 36, cy), layer,
                                  icon_size)
        nodes['rest'] = tuple(nodes['icon'].position)
        x = cx - bw / 2 + 72
        name = '{}  Lv {}'.format(u.name, u.level)
        nodes['name'] = label(name, (x, cy + 18), layer, self.small + 2,
                              GOLD if u.boss else TEXT, bold=True,
                              anchor=(0, 0.5))
        nodes['hp_text'] = label('', (cx + bw / 2 - 10, cy + 18), layer,
                                 self.small - 1, DIM, anchor=(1, 0.5))
        nodes['hp'] = Bar(layer, x, cy, bw - 82, 10, GOOD)
        nodes['shield'] = Bar(layer, x, cy - 9, bw - 82, 4, SHIELD)
        nodes['status'] = label('', (x, cy - 24), layer, self.small - 2,
                                ACCENT, anchor=(0, 0.5))
        return nodes

    # ------------------------------------------------------------ frame
    def update(self, dt):
        b = self.battle
        speed = 1.0 / self.time_factor()
        self.clock += dt
        self.step_delay = STEP_DELAY / speed
        for anim in self.animators.values():
            anim.speed = speed
            anim.update(dt)
        self.flush_events()
        self.process_due()
        idle = self.clock >= self.busy_until and not self.timeline

        if b.result and idle:
            if self.summary is None:
                if self.arena:
                    self.summary = self.game.profile.finish_arena(b)
                else:
                    self.summary = self.game.profile.finish_battle(
                        self.stage_id, b)
                if self.recorder:
                    self.recorder.observe(b.drain_events())
                    self.record = self.recorder.finish(self.summary)
                    self.game.record_battle(self.record)
                self.game.save()
            if self.overlay is None:
                self.show_result()
            return
        if self.summary is not None:
            return

        if idle:
            if b.awaiting:
                if self.auto_on:
                    self.timer += dt
                    if self.timer >= self.step_delay:
                        self.timer = 0.0
                        b.act(*choose(b, b.actor))
                        self.set_mode('idle')
            elif not b.result:
                self.timer += dt
                if self.timer >= self.step_delay:
                    self.timer = 0.0
                    b.step()
                    # Skip straight past turns that need no pause.
                    while not b.result and not b.awaiting and \
                            not self._visible():
                        b.step()
            self.flush_events()
            self.process_due()
        self.refresh()
        busy = not (self.clock >= self.busy_until and not self.timeline)
        key = (b.actor.uid if b.awaiting and b.actor and not busy else None,
               self.mode, self.pending, self.auto_on)
        if key != self.menu_key:
            self.menu_key = key
            self.rebuild_menu()

    def _visible(self):
        return any(e['type'] in ('action', 'damage', 'heal', 'wave', 'fall')
                   for e in self.battle.events)

    # ------------------------------------------------------------ timeline
    # The engine resolves a whole action at once. The screen plays it back on
    # a timeline: a melee hero runs to the target first, so the hits (and the
    # HP bars) only change when he arrives; between waves the heroes run off
    # to the right before the next wave appears.

    def schedule(self, due, ev):
        self.seq += 1
        self.timeline.append((due, self.seq, ev))

    def flush_events(self):
        events = self.battle.drain_events()
        if self.recorder:
            self.recorder.observe(events)
        for ev in events:
            t = ev['type']
            if t in LOG_ONLY_EVENTS:     # for the battle log, nothing to show
                continue
            now = self.clock if self.cursor is None else max(self.clock,
                                                              self.cursor)
            if t == 'turn':
                self.cursor = None
                continue
            if t == 'action' and self.approaches(ev):
                arrive, back = self.plan_approach(ev)
                self.schedule(self.clock, ev)
                self.cursor = arrive             # hits land on arrival
                self.schedule(back, {'type': '_return', 'unit': ev['unit']})
                continue
            if t == 'wave' and ev['index'] > 0:
                start = max(now, self.busy_until)
                exit_time = self.exit_duration()
                self.schedule(start, {'type': '_exit'})
                self.schedule(start + exit_time, ev)
                self.busy_until = start + exit_time
                continue
            if t == 'end':
                self.schedule(max(now, self.busy_until), ev)
                continue
            self.schedule(now, ev)

    def process_due(self):
        self.timeline.sort(key=lambda e: (e[0], e[1]))
        while self.timeline and self.timeline[0][0] <= self.clock:
            _, _, ev = self.timeline.pop(0)
            self.handle(ev)
        self.finish_combo()

    def handle(self, ev):
        t = ev['type']
        if t in ('wave', 'summon'):
            # Redraw the enemy side now so later events find new units.
            self.build_units(enemies_only=True)
        if t == 'damage':
            self.show_hit(ev)
            self.set_shown_hp(ev['target'], ev.get('hp'))
            anim = self.animators.get(ev['target'].uid)
            if anim and ev['target'].alive and not anim.busy:
                anim.play('hurt')
        elif t == 'heal':
            self.set_shown_hp(ev['target'], ev.get('hp'))
            self.float_on(ev['target'], '+{}'.format(ev['amount']),
                          FLOAT_COLORS['heal'], 30)
            sounds.play('heal')
        elif t == 'miss':
            self.float_on(ev['target'], 'Miss', DIM, 28)
            sounds.play('miss')
        elif t == 'boss':
            self.banner(ev['unit'].name, ev.get('intro', ''), BAD)
            sounds.play('boss')
            self.hold(BANNER_TIME * self.time_factor() + 0.3)
        elif t == 'telegraph':
            self.banner('Warning!', ev['text'], GOLD, 1.4)
            self.float_on(ev['unit'], ev['ability'] + '...', GOLD, 24, dy=46,
                          duration=1.4)
            sounds.play('telegraph')
            self.hold(1.4 * self.time_factor() + 0.2)
        elif t == 'asleep':
            self.float_on(ev['unit'], 'Zzz', '#9fb7ff', 26)
        elif t == 'cleanse':
            self.float_on(ev['target'], 'Cleansed', FLOAT_COLORS['heal'], 22)
        elif t == 'parry':
            self.float_on(ev['unit'], 'Parry!', GOLD, 26)
            anim = self.animators.get(ev['unit'].uid)
            if anim:
                anim.play('parry')
        elif t == 'action':
            self.finish_combo()
            self.attacker = ev['unit']
            self.hits = {}            # target uid -> [damage, ...]
            self.lunges = 0
            self.float_on(ev['unit'], ev['ability'], TEXT, 20, dy=46,
                          duration=1.0)
            anim = self.animators.get(ev['unit'].uid)
            if anim and not anim.running:
                length = anim.play(ev.get('ability_id') or 'attack') \
                    or anim.play('attack')
                self.hold(length)
        elif t == '_return':
            self.run_home(ev['unit'])
        elif t == '_strike':
            anim = self.animators.get(ev['unit'].uid)
            if anim:
                anim.play(ev['role'])
        elif t == '_exit':
            self.run_off()
        elif t == 'enrage':
            self.float_on(ev['unit'], 'Enraged!', BAD, 30, dy=46)
            self.banner('{} is enraged!'.format(ev['unit'].name), '', BAD, 1.0)
            self.screen_shake()
            sounds.play('enrage')
        elif t == 'fall':
            sounds.play('fall')
            n = self.unit_nodes.get(ev['unit'].uid)
            anim = self.animators.get(ev['unit'].uid)
            if anim and anim.clip('fall'):
                anim.play('fall', hold=True)
            elif n:
                n['icon'].run_action(Action.fade_to(0.25, 0.5))
        elif t == 'end':
            sounds.play('victory' if ev['result'] == 'victory' else 'defeat')
        if t == 'end' and ev['result'] == 'victory':
            for h in self.battle.living(self.battle.heroes):
                anim = self.animators.get(h.uid)
                if anim:
                    anim.play('victory', hold=True)
        elif t == 'wave':
            self.run_in()
            if ev['index'] > 0 and not any(e.boss for e in
                                           self.battle.enemies):
                sounds.play('wave')
                w, h = self.game.size
                self.float_text('Wave {}'.format(ev['index'] + 1),
                                (w / 2, h * 0.62), GOLD, 46, 1.4)

    def hold(self, seconds):
        """Keep the next turn from starting for this long."""
        self.busy_until = max(self.busy_until, self.clock + seconds)

    def set_shown_hp(self, unit, hp):
        n = self.unit_nodes.get(unit.uid)
        if n is not None and hp is not None:
            n['shown_hp'] = hp

    # ------------------------------------------------------------ running
    def time_scale(self):
        return self.time_factor()

    def runner(self, unit):
        """(node, animator, block) for a hero who can run, else None."""
        n = self.unit_nodes.get(unit.uid)
        anim = self.animators.get(unit.uid)
        if n is None or anim is None or not anim.clip('enter'):
            return None
        return n['mover'], anim, n

    def approaches(self, ev):
        """Melee heroes run to a single enemy target for physical moves."""
        u = ev['unit']
        if not u.is_hero or not self.runner(u):
            return False
        if not self.animators[u.uid].info.get('melee'):
            return False
        ab = load('abilities')[ev['ability_id']]
        if ab['target'] != 'enemy' or not ev['targets']:
            return False
        stats = [e['stat'] for e in ab['effects'] if e['type'] == 'damage']
        stats = [u.attack_stat if st == 'main' else st for st in stats]
        return 'atk' in stats

    def plan_approach(self, ev):
        """Start the run to the target now. Returns (arrive, leave) times."""
        u = ev['unit']
        node, anim, n = self.runner(u)
        target = self.unit_nodes.get(ev['targets'][0].uid)
        if target is None:
            return self.clock, self.clock
        tx, ty = target['center']
        tw, th = target['size']
        dest = (tx - tw / 2 - 20, ty - th / 2 + 2)   # just left of the enemy
        hx, hy = n['home']
        dist = ((dest[0] - hx) ** 2 + (dest[1] - hy) ** 2) ** 0.5
        k = self.time_scale()
        go = dist / RUN_SPEED * k
        hits = sum(1 for e in load('abilities')[ev['ability_id']]['effects']
                   if e['type'] == 'damage')
        anim.run_for('enter', go, RUN_ANIM_SPEED)
        node.remove_all_actions()
        node.run_action(Action.move_to(dest[0], dest[1], go))
        arrive = self.clock + go
        timing = anim.timing(ev['ability_id'])
        if timing:
            # Swing on arrival; the hits land on the animation's hit frame.
            length, hit = timing[0] * k, timing[1] * k
            self.schedule(arrive, {'type': '_strike', 'unit': u,
                                   'role': ev['ability_id']})
            land = arrive + hit
            leave = max(arrive + length, land + HIT_GAP * (hits - 1) * k)
        else:
            land = arrive
            leave = arrive + (STRIKE_TIME + HIT_GAP * (hits - 1)) * k
        self.busy_until = max(self.busy_until, leave + go)
        return land, leave

    def run_home(self, unit):
        r = self.runner(unit)
        if r is None:
            return
        node, anim, n = r
        hx, hy = n['home']
        x, y = node.position
        back = ((hx - x) ** 2 + (hy - y) ** 2) ** 0.5 / RUN_SPEED \
            * self.time_scale()
        node.x_scale = -1.0                     # face home while running
        anim.run_for('enter', back, RUN_ANIM_SPEED,
                     then=lambda: setattr(node, 'x_scale', 1.0))
        node.remove_all_actions()
        node.run_action(Action.move_to(hx, hy, back))
        self.hold(back)

    def exit_duration(self):
        w = self.game.size[0]
        far = 0.0
        for h in self.battle.living(self.battle.heroes):
            r = self.runner(h)
            if r:
                far = max(far, w + EXIT_MARGIN - r[0].position[0])
        return far / RUN_SPEED * self.time_scale()

    def run_off(self):
        """Wave cleared: heroes run off the right edge of the screen."""
        w = self.game.size[0]
        for h in self.battle.living(self.battle.heroes):
            r = self.runner(h)
            if not r:
                continue
            node, anim, n = r
            x, y = node.position
            t = (w + EXIT_MARGIN - x) / RUN_SPEED * self.time_scale()
            anim.run_for('enter', t, RUN_ANIM_SPEED)
            node.remove_all_actions()
            node.run_action(Action.move_to(w + EXIT_MARGIN, y, t))

    def run_in(self):
        """At the start of each wave, heroes run in from the left edge to
        their place; the fight waits until they arrive."""
        longest = 0.0
        for h in self.battle.living(self.battle.heroes):
            r = self.runner(h)
            if not r:
                continue
            node, anim, n = r
            hx, hy = n['home']
            start = -EXIT_MARGIN if self.battle.wave_index > 0 else \
                hx - RUN_IN_DISTANCE
            t = (hx - start) / RUN_SPEED * self.time_scale() \
                if self.battle.wave_index > 0 else \
                anim.play('enter') or 0.0
            node.remove_all_actions()
            node.x_scale = 1.0
            node.position = (start, hy)
            if self.battle.wave_index > 0:
                anim.run_for('enter', t, RUN_ANIM_SPEED)
            node.run_action(Action.move_to(hx, hy, t))
            longest = max(longest, t)
        self.hold(longest)

    # ------------------------------------------------------------ hits
    def show_hit(self, ev):
        """One hit: lunge, shake and a damage number, staggered so each hit
        of a multi-hit move gets its own beat."""
        target = ev['target']
        hits = getattr(self, 'hits', {})
        index = len(hits.get(target.uid, []))
        hits.setdefault(target.uid, []).append(ev['amount'])
        self.hits = hits
        delay = index * HIT_GAP
        attacker = getattr(self, 'attacker', None)
        swings = attacker is not None and attacker.uid in self.animators and \
            self.animators[attacker.uid].clip('attack')
        if ev['source'] is attacker and not swings and \
                index >= getattr(self, 'lunges', 0):
            self.lunge(attacker, delay)
            self.lunges = index + 1
        crit = ev['kind'] == 'crit'
        self.float_on(target, str(ev['amount']) + ('!' if crit else ''),
                      FLOAT_COLORS.get(ev['kind'], TEXT),
                      CRIT_SIZE if crit else DMG_SIZE,
                      dx=index * HIT_SPREAD, delay=delay, pop=crit)
        self.shake(target, delay)
        self.flash(target, delay)
        source = ev.get('source')
        if crit or (source is not None and getattr(source, 'boss', False)):
            self.screen_shake(delay)
        sounds.play('crit' if crit else 'hit')
        # Hold the next turn until every hit has played.
        self.hold(delay + 0.05)

    def finish_combo(self):
        """After a multi-hit move, show the hit count and total."""
        hits = getattr(self, 'hits', {})
        for uid, amounts in hits.items():
            if len(amounts) > 1:
                n = self.unit_nodes.get(uid)
                if n:
                    cx, cy = n['center']
                    self.float_text('{} hits: {}'.format(len(amounts),
                                                         sum(amounts)),
                                    (cx + 40, cy + 30), GOLD, 22, 1.3,
                                    delay=len(amounts) * HIT_GAP)
        self.hits = {}

    def lunge(self, unit, delay=0.0):
        n = self.unit_nodes.get(unit.uid)
        if not n:
            return
        step = 16 if unit.is_hero else -16
        rx, ry = n['rest']
        n['icon'].run_action(Action.sequence(
            Action.wait(delay), Action.move_by(step, 0, 0.06),
            Action.move_to(rx, ry, 0.08)))       # always lands back at rest

    def refresh(self):
        b = self.battle
        if self.arena:
            self.title.text = b.stage['name']
        else:
            self.title.text = '{} {}  ·  Wave {}/{}'.format(
                self.stage_id, b.stage.get('name', ''), b.wave_index + 1,
                b.wave_count)
        targets = []
        if self.mode == 'target' and self.pending and b.awaiting:
            targets = b.valid_targets(b.actor, self.pending)
        for n in self.unit_nodes.values():
            u = n['unit']
            # HP as of the last hit shown, so bars drop when blows land.
            hp = n['shown_hp']
            frac = hp / u.max_hp
            n['hp'].set(frac, hp_color(frac))
            n['shield'].set(min(1.0, u.shield / u.max_hp))
            n['hp_text'].text = '{}/{}'.format(hp, u.max_hp)
            words = []
            for s in u.statuses:
                word = STATUS_WORDS.get(s['kind'])
                if word and s.get('turns'):
                    word = '{} {}'.format(word, s['turns'])   # turns left
                if word and word not in words:
                    words.append(word)
            if u.enraged:
                words.append('ENRAGED')
            n['status'].text = '  '.join(words)
            anim = self.animators.get(u.uid)
            if anim and u.alive:
                want = 'ready' if (b.awaiting and u is b.actor) else 'idle'
                anim.set_base(anim.info.get(want, 'idle'))
            if u in targets:
                n['bg'].color, n['bg'].alpha = ROW_TARGET, 1.0
            elif b.awaiting and u is b.actor:
                n['bg'].color, n['bg'].alpha = ROW_ACTIVE, 1.0
            else:
                n['bg'].alpha = 0.0
        self.draw_order()
        lines = b.log[-LOG_LINES:]
        for i, lab in enumerate(self.log_labels):
            idx = len(lines) - 1 - i
            lab.text = lines[idx][:56] if idx >= 0 else ''
            lab.color = TEXT if i == 0 else DIM

    def draw_order(self):
        """Who acts next, left to right, under the title."""
        g = self.game
        w, h = g.size
        b = self.battle
        units = ([b.actor] if b.awaiting and b.actor else []) + \
            b.upcoming(ORDER_SHOWN)
        units = units[:ORDER_SHOWN]
        key = (b.awaiting, tuple(u.uid for u in units))
        layer = getattr(self, 'order_layer', None)
        if layer is not None and layer.parent is not None and \
                key == getattr(self, 'order_key', None):
            return                     # unchanged: redraw only when it moves
        self.order_key = key
        if layer is None or layer.parent is None:
            layer = self.order_layer = Node(parent=g)
        for n in list(layer.children):
            n.remove_from_parent()
        if not units:
            return
        y, x = h - 76, 24
        label('Next:', (x, y), layer, self.small - 1, DIM, anchor=(0, 0.5))
        x += self.small * 3.4
        cw = min(92, (w * 0.55 - x) / ORDER_SHOWN - 6)
        for i, u in enumerate(units):
            color = (ACCENT if i == 0 and b.awaiting else
                     (PANEL_HI if u.is_hero else '#4a2830'))
            rect((x + cw / 2, y), (cw, 26), color, layer)
            label('{} {}'.format(u.icon, u.name.replace('Elite ', '')[:8]),
                  (x + cw / 2, y), layer, self.small - 3, TEXT)
            x += cw + 6

    # ------------------------------------------------------------ menu
    def rebuild_menu(self):
        g = self.game
        w, h = g.size
        for n in list(self.menu_layer.children):
            n.remove_from_parent()
        self.ability_buttons = []
        b = self.battle
        if not b.awaiting or b.result:
            return
        u = b.actor
        x0, x1 = w * 0.40, w - 18
        top = self.panel_h - 20
        if self.auto_on:
            label('Auto: {} is choosing...'.format(u.name),
                  ((x0 + x1) / 2, top - 10), self.menu_layer, self.small + 4,
                  ACCENT, bold=True)
            return
        if self.mode == 'target':
            ab = load('abilities')[self.pending]
            title = '{}: tap a target (or the button again to cancel)'.format(
                ab['name'])
        else:
            title = "{}'s turn: choose an ability".format(u.name)
        label(title, (x0, top - 6), self.menu_layer, self.small + 3, ACCENT,
              bold=True, anchor=(0, 0.5))
        abilities = load('abilities')
        n = len(u.abilities)
        cols = 2 if n <= 4 else 3
        rows = max(1, (n + cols - 1) // cols)
        gap = 10
        bw = (x1 - x0 - gap * (cols - 1)) / cols
        bh = min(88, (top - 34 - 12) / max(2, rows) - gap)
        for i, ab_id in enumerate(u.abilities):
            ab = abilities[ab_id]
            r, c = i // cols, i % cols
            cx = x0 + bw / 2 + c * (bw + gap)
            cy = top - 34 - bh / 2 - r * (bh + gap)
            cd = u.cooldowns.get(ab_id, 0)
            ready = cd == 0
            name = ab['name'] + ('' if ready else '  (ready in {})'.format(cd))
            selected = self.pending == ab_id
            btn = Button(self.menu_layer, '', (cx, cy), (bw, bh),
                         lambda a=ab_id: self.pick(a), enabled=ready,
                         color=PANEL_HI if selected else None)
            label(name, (cx - bw / 2 + 12, cy + bh * 0.22), self.menu_layer,
                  self.small + 2, TEXT if ready else DIM, bold=True,
                  anchor=(0, 0.5))
            lv = u.ability_levels.get(ab_id, 1)
            badge = 'Lv {}'.format(lv) if lv > 1 else ''
            full = self.battle.cooldown(u, ab_id)
            if full:
                badge += ('  ·  ' if badge else '') + 'CD {}'.format(full)
            if badge:
                label(badge, (cx + bw / 2 - 10, cy + bh * 0.22),
                      self.menu_layer, self.small - 3, GOLD, anchor=(1, 0.5))
            desc = ab['desc']
            if ab_id == 'attack':
                desc = '80% {} to one enemy. Always available.'.format(
                    u.attack_stat.upper())
            size = self.small - 2
            fit = max(1, int((bh * 0.52) // (size * 1.25)) + 1)
            paragraph(desc, cx - bw / 2 + 12, cy - bh * 0.08, bw - 24,
                      self.menu_layer, size, DIM, gap=1.25, max_lines=fit)
            self.ability_buttons.append(btn)

    def pick(self, ability_id):
        b = self.battle
        if self.mode == 'target' and self.pending == ability_id:
            self.set_mode('idle')
            return
        if b.needs_target(ability_id):
            options = b.valid_targets(b.actor, ability_id)
            if len(options) == 1:
                self.use(ability_id, options[0])
            else:
                self.pending = ability_id
                self.mode = 'target'
            return
        self.use(ability_id, None)

    def use(self, ability_id, target):
        if self.battle.act(ability_id, target):
            self.timer = 0.0
        self.set_mode('idle')

    def set_mode(self, mode):
        self.mode = mode
        if mode == 'idle':
            self.pending = None

    # ------------------------------------------------------------ top bar
    def toggle_auto(self):
        if not self.unlocked:
            return
        self.game.auto = not self.game.auto
        self.game.save_settings()
        self.set_mode('idle')
        self.make_top_buttons()

    def toggle_speed(self):
        if not self.unlocked:
            return
        self.game.speed = self.game.speed % max(SPEED_FACTORS) + 1   # 1, 2, 3
        self.game.save_settings()
        self.make_top_buttons()

    def toggle_sound(self):
        self.game.toggle_sound()
        self.make_top_buttons()

    def retreat(self):
        if self.recorder and self.summary is None:
            self.game.record_battle(self.recorder.finish(retreated=True))
        if self.arena:              # the fight is used up; no points
            self.game.profile.new_rivals()
            self.game.save()
            self.game.show_arena()
        else:
            self.game.show_home()

    # ------------------------------------------------------------ touch
    def touch(self, p):
        if self.summary is not None:
            if self.overlay is not None:
                for btn in getattr(self, 'result_buttons', []):
                    if btn.contains(p):
                        btn.press()
                        return
            return
        for btn in self.top_buttons:
            if btn.contains(p):
                btn.press()
                return
        for btn in getattr(self, 'ability_buttons', []):
            if btn.contains(p):
                btn.press()
                return
        if self.mode == 'target' and self.pending:
            options = self.battle.valid_targets(self.battle.actor, self.pending)
            for n in self.unit_nodes.values():
                cx, cy = n['center']
                bw, bh = n['size']
                if abs(p[0] - cx) <= bw / 2 and abs(p[1] - cy) <= bh / 2 \
                        and n['unit'] in options:
                    self.use(self.pending, n['unit'])
                    return

    # ------------------------------------------------------------ effects
    def float_on(self, unit, text, color, size, dy=0, duration=0.9, dx=0,
                 delay=0.0, pop=False):
        n = self.unit_nodes.get(unit.uid)
        if not n:
            return
        cx, cy = n['center']
        self.float_text(text, (cx - 60 + dx, cy + dy), color, size, duration,
                        delay, pop)

    def float_text(self, text, pos, color, size, duration=0.9, delay=0.0,
                   pop=False):
        n = label(text, (pos[0], pos[1] + 10), self.game, size, color,
                  bold=True)
        n.z_position = 5
        steps = []
        if delay > 0:
            n.alpha = 0.0
            steps += [Action.wait(delay), Action.fade_to(1.0, 0.01)]
        if pop:                      # crits swell, then settle
            steps += [Action.scale_to(1.45, 0.08), Action.scale_to(1.0, 0.12)]
        steps += [Action.group(Action.move_by(0, 60, duration),
                               Action.fade_to(0, duration)),
                  Action.remove()]
        n.run_action(Action.sequence(*steps))

    def flash(self, unit, delay=0.0):
        n = self.unit_nodes.get(unit.uid)
        if n:
            n['flash'].run_action(Action.sequence(
                Action.wait(delay), Action.fade_to(FLASH_ALPHA, 0.03),
                Action.fade_to(0.0, 0.22)))

    def screen_shake(self, delay=0.0):
        layer = self.unit_layer
        layer.run_action(Action.sequence(
            Action.wait(delay), Action.move_by(SHAKE, 0, 0.03),
            Action.move_by(-2 * SHAKE, SHAKE / 2, 0.05),
            Action.move_by(SHAKE, -SHAKE / 2, 0.04),
            Action.move_to(0, 0, 0.03)))       # always back where it was

    def banner(self, title, line, color=GOLD, seconds=BANNER_TIME):
        """A band across the field: a boss's name and entrance line, or a
        warning that a big attack is coming."""
        g = self.game
        w, h = g.size
        y = h * 0.62
        layer = Node(parent=g)
        layer.z_position = 8
        band = rect((w / 2, y), (w, 120 if line else 70), '#000000', layer)
        band.alpha = 0.72
        label(title, (w / 2, y + (20 if line else 0)), layer, 44, color,
              bold=True)
        if line:
            label(line, (w / 2, y - 26), layer, self.small + 3, TEXT)
        layer.alpha = 0.0
        layer.run_action(Action.sequence(
            Action.fade_to(1.0, 0.2), Action.wait(seconds * self.time_factor()),
            Action.fade_to(0.0, 0.3), Action.remove()))

    def shake(self, unit, delay=0.0):
        n = self.unit_nodes.get(unit.uid)
        if n:
            rx, ry = n['rest']
            n['icon'].run_action(Action.sequence(
                Action.wait(delay),
                Action.move_by(6, 0, 0.04), Action.move_by(-12, 0, 0.08),
                Action.move_to(rx, ry, 0.04)))   # always lands back at rest

    def show_arena_result(self):
        g = self.game
        p = g.profile
        w, h = g.size
        s = self.summary
        won = s['result'] == 'victory'
        nodes = [label('Victory!' if won else 'Defeated', (w / 2, h * 0.74),
                       g, 58, GOLD if won else BAD, bold=True),
                 label('against ' + s['rival']['name'], (w / 2, h * 0.64), g,
                       24, TEXT),
                 label('+{} Arena Points'.format(s['points']),
                       (w / 2, h * 0.55), g, 26, GOLD, bold=True),
                 label('Rating {} ({:+d})  ·  {}'.format(
                     s['rating'], s['rating_change'], s['tier']),
                     (w / 2, h * 0.48), g, 22, TEXT)]
        if s['promoted']:
            nodes.append(label('Promoted to {}!'.format(s['tier']),
                               (w / 2, h * 0.41), g, 26, ACCENT, bold=True))
        layer = Node(parent=g)
        layer.z_position = 12
        bw, by = 220, h * 0.28
        left = p.arena_fights_left()
        self.result_buttons = [
            Button(layer, 'Next fight' if left else 'Arena',
                   (w / 2 - bw / 2 - 12, by), (bw, 54), g.show_arena,
                   font_size=22, color=ACCENT),
            Button(layer, 'Campaign', (w / 2 + bw / 2 + 12, by), (bw, 54),
                   g.show_home, font_size=22)]
        self.add_copy_button(layer)
        nodes.append(layer)
        for n in nodes:
            n.z_position = max(n.z_position, 11)

    def add_copy_button(self, layer):
        """A small 'Copy stats' button at the top right of the results, to
        paste this battle's numbers to Claude."""
        if not self.record:
            return
        g = self.game
        w, h = g.size

        def copy():
            note = g.copy_records([self.record])
            self.copy_note.text = note

        self.result_buttons.append(Button(layer, 'Copy stats',
                                          (w - 110, h - 40), (180, 44), copy,
                                          font_size=self.small + 1))
        self.copy_note = label('', (w - 24, h - 80), layer, self.small - 1,
                               GOOD, anchor=(1, 0.5))

    def show_result(self):
        g = self.game
        w, h = g.size
        s = self.summary
        self.overlay = rect((w / 2, h / 2), (w, h), '#000000', g)
        self.overlay.alpha = 0.78
        self.overlay.z_position = 10
        if s.get('arena'):
            self.show_arena_result()
            return
        nodes = []
        won = s['result'] == 'victory'
        nodes.append(label('Victory!' if won else 'Defeated',
                           (w / 2, h * 0.78), g, 58, GOLD if won else BAD,
                           bold=True))
        y = h * 0.66
        if won:
            nodes.append(label(stars_text(s['stars']), (w / 2, y), g, 60,
                               GOLD))
            y -= 56
            fallen = s['fallen']
            nodes.append(label('No one fell!' if fallen == 0 else
                               '{} hero{} fell'.format(
                                   fallen, '' if fallen == 1 else 'es'),
                               (w / 2, y), g, 22, TEXT))
            y -= 36
            team = s.get('team') or {'exp': 0, 'levels': []}
            text = '+{} EXP for each hero{}  ·  +{} Team EXP'.format(
                s['exp'], '  (+{} resting)'.format(s['resting_exp'])
                if s.get('resting_exp') and len(g.profile.heroes) >
                len(g.profile.party) else '', team['exp'])
            if team['levels']:
                text += '  ·  Team Level {}!'.format(team['levels'][-1])
            nodes.append(label(text, (w / 2, y), g, 22,
                               ACCENT if team['levels'] else TEXT,
                               bold=bool(team['levels'])))
            y -= 36
            if s.get('wallet'):
                from .widgets import cost_text
                text = cost_text(s['wallet'])
                if s.get('star_gold'):
                    text += '   (★ {} gold for new stars)'.format(
                        s['star_gold'])
                nodes.append(label(text, (w / 2, y), g, 20, GOLD))
                y -= 32
            if s.get('stones'):
                row = Node(parent=g)
                x = 0
                for hid, n in s['stones'].items():
                    x = stone_count(row, hid, x, y, 40, '{} +{}'.format(
                        short_name(hid), n), GOLD, 20) + 28
                row.position = (w / 2 - (x - 28) / 2, 0)
                nodes.append(row)
                y -= 46
            if s['loot']:
                items = [g.profile.items[i] for i in s['loot']
                         if i in g.profile.items]
                rar = load('rarities')
                nodes.append(label('Loot', (w / 2, y), g, 22, GOLD,
                                   bold=True))
                y -= 28
                for it in items[:LOOT_LINES]:
                    nodes.append(label(it['name'], (w / 2, y), g, 19,
                                       rar[it['rarity']]['color'],
                                       bold=it['rarity'] != 'common'))
                    y -= 25
                if len(items) > LOOT_LINES:
                    nodes.append(label('+{} more'.format(
                        len(items) - LOOT_LINES), (w / 2, y), g, 17, DIM))
                    y -= 25
                y -= 8
            if s['bag_full']:
                nodes.append(label('Bag full: {} item{} left behind. Scrap '
                                   'some gear.'.format(
                                       s['bag_full'],
                                       '' if s['bag_full'] == 1 else 's'),
                                   (w / 2, y), g, 18, BAD))
                y -= 30
            for text, learned in level_lines(s['levels']):
                nodes.append(label(text, (w / 2, y), g, 20,
                                   GOLD if learned else TEXT))
                y -= 30
            if s['joined']:
                nodes.append(label('{} joins your party!'.format(
                    load('heroes')[s['joined']]['name']),
                    (w / 2, y - 6), g, 24, ACCENT, bold=True))
                y -= 40
            if s['recruit']:
                nodes.append(label('An old friend wants to rejoin you!',
                                   (w / 2, y - 6), g, 24, ACCENT, bold=True))
                y -= 40
        else:
            nodes.append(label('Level up on earlier stages, then try again.',
                               (w / 2, y), g, 22, TEXT))
            y -= 40
        # Again replays the stage, unless a new hero is waiting to be met.
        p = g.profile
        self.result_buttons = []
        bw, by = 200, max(60, y - 40)
        can_again = not (p.pending_join or (p.pending_recruit and
                                            p.recruit_options())) and \
            p.can_start_stage(self.stage_id)
        layer = Node(parent=g)
        layer.z_position = 12
        if can_again:
            self.result_buttons.append(Button(
                layer, 'Again', (w / 2 - bw / 2 - 12, by), (bw, 54),
                lambda: g.start_stage(self.stage_id), font_size=22,
                color=ACCENT))
        self.result_buttons.append(Button(
            layer, 'Continue', (w / 2 + (bw / 2 + 12 if can_again else 0), by),
            (bw, 54), g.show_home, font_size=22))
        self.add_copy_button(layer)
        nodes.append(layer)
        for n in nodes:
            n.z_position = max(n.z_position, 11)
