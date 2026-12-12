"""The battle screen, landscape iPad.

  +--------------------------------------------------------------+
  | Stage 1-3 · Wave 2/3                    [Retreat][Auto][1x]   |
  |   heroes (up to 4)                 enemies (up to 4)          |
  +-------------------------+------------------------------------+
  | battle log              | whose turn + ability buttons        |
  +-------------------------+------------------------------------+
"""
from scene import Action, Node

from engine.auto import choose
from engine.data import load
from engine.units import short_name

from .game import Screen
from .sprites import RUN_IN_DISTANCE, hero_figure
from .widgets import (ACCENT, BAD, BTN, DIM, GOLD, GOOD, PANEL, PANEL_HI,
                      SHIELD, TEXT, Bar, Button, hp_color, label, paragraph,
                      rect,
                      stars_text)

STEP_DELAY = 0.6          # seconds between actions at 1x
FAST_FACTOR = 0.4         # delay multiplier at 2x
LOG_LINES = 6
HIT_GAP = 0.22            # seconds between the hits of a multi-hit move
HIT_SPREAD = 26           # each later hit's number floats a little further right
ROW_ACTIVE = '#4a3a24'
ROW_TARGET = '#2f4a35'

FLOAT_COLORS = {'phys': TEXT, 'magic': '#8fc4ff', 'crit': GOLD,
                'burn': '#ff9a5c', 'poison': '#b48cff', 'counter': ACCENT,
                'heal': '#7ee08a'}

STATUS_WORDS = {'taunt': 'TAUNT', 'burn': 'BURN', 'poison': 'POISON',
                'slow': 'SLOW', 'parry': 'PARRY', 'valor': 'ATK+',
                'valor_mag': 'MAG+', 'braced': 'DEF+', 'courage': 'DEF+',
                'courage_res': 'RES+', 'regen': 'REGEN', 'stand_firm': 'DEF+'}


def boss_in_middle(units):
    """Display order with any boss in the centre of the line."""
    bosses = [u for u in units if u.boss]
    if not bosses:
        return list(units)
    others = [u for u in units if not u.boss]
    middle = len(others) // 2
    return others[:middle] + bosses + others[middle:]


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
        # Auto and Speed unlock once this stage has been cleared with 3 stars.
        self.unlocked = game.profile.stars.get(stage_id, 0) >= 3

    @property
    def auto_on(self):
        return self.unlocked and self.game.auto

    @property
    def fast_on(self):
        return self.unlocked and self.game.fast

    # ------------------------------------------------------------ layout
    def build(self):
        g = self.game
        w, h = g.size
        self.small = max(12, int(h * 0.016))
        self.panel_h = h * 0.30
        ph = self.panel_h
        self.menu_key = None
        self.overlay = None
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
                     ('Speed 2x' if g.fast else 'Speed 1x', self.toggle_speed,
                      ACCENT if g.fast else BTN, True)]
        else:
            specs = [('Retreat', self.retreat, BTN, True),
                     ('Auto  🔒', self.toggle_auto, None, False),
                     ('Speed  🔒', self.toggle_speed, None, False)]
        x = w - 24
        for text, cb, color, enabled in reversed(specs):
            bw = 130
            self.top_buttons.append(Button(self.top_layer, text,
                                           (x - bw / 2, h - 36), (bw, 44), cb,
                                           enabled=enabled, font_size=s,
                                           color=color))
            x -= bw + 10
        if not self.unlocked:
            label('Clear this stage with 3 stars to unlock Auto and Speed',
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
        field_top, field_bot = h - 76, self.panel_h + 10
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
                 'block': layer}
        nodes['bg'] = rect((cx, cy), (bw, bh), PANEL, layer)
        nodes['bg'].alpha = 0.0
        icon_size = 52 if u.boss else 40
        anim = None
        if u.is_hero:
            node, anim = hero_figure(layer, u.source_id,
                                     (cx - bw / 2 + 18, cy - bh / 2 + 2),
                                     min(bh + 24, 124))
            if anim is None:          # no art yet: keep the emoji
                node.remove_from_parent()
        if anim:
            anim.sset.preload()       # no hitch the first time a move plays
            nodes['icon'] = node
            self.animators[u.uid] = anim
            if not u.alive:
                if anim.clip('fall'):
                    anim.pose_end('fall')
                else:
                    node.alpha = 0.25
        else:
            nodes['icon'] = label(u.icon, (cx - bw / 2 + 36, cy), layer,
                                  icon_size)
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
        if self.summary is None and b.result:
            self.summary = self.game.profile.finish_battle(self.stage_id, b)
            self.game.save()
        if self.summary is not None:
            if self.overlay is None:
                self.flush_events()
                self.show_result()
            return

        delay = STEP_DELAY * (FAST_FACTOR if self.fast_on else 1.0)
        self.step_delay = delay
        for uid, anim in self.animators.items():
            anim.speed = 1.0 / FAST_FACTOR if self.fast_on else 1.0
            anim.update(dt)
        if b.awaiting:
            if self.auto_on:
                self.timer += dt
                if self.timer >= delay:
                    self.timer = 0.0
                    b.act(*choose(b, b.actor))
                    self.set_mode('idle')
        else:
            self.timer += dt
            if self.timer >= delay:
                self.timer = 0.0
                b.step()
                # Skip straight past turns that need no pause.
                while not b.result and not b.awaiting and not self._visible():
                    b.step()
        self.flush_events()
        self.refresh()
        key = (b.actor.uid if b.awaiting and b.actor else None, self.mode,
               self.pending, self.auto_on)
        if key != self.menu_key:
            self.menu_key = key
            self.rebuild_menu()

    def _visible(self):
        return any(e['type'] in ('action', 'damage', 'heal', 'wave', 'fall')
                   for e in self.battle.events)

    def flush_events(self):
        for ev in self.battle.drain_events():
            t = ev['type']
            if t in ('wave', 'summon'):
                # Redraw the enemy side now so later events find new units.
                self.build_units(enemies_only=True)
            if t == 'damage':
                self.show_hit(ev)
                anim = self.animators.get(ev['target'].uid)
                if anim and ev['target'].alive and not anim.busy:
                    anim.play('hurt')
            elif t == 'heal':
                self.float_on(ev['target'], '+{}'.format(ev['amount']),
                              FLOAT_COLORS['heal'], 26)
            elif t == 'miss':
                self.float_on(ev['target'], 'Miss', DIM, 24)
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
                if anim:
                    length = anim.play(ev.get('ability_id') or 'attack') \
                        or anim.play('attack')
                    # Let the animation finish before the next turn starts.
                    self.timer = min(self.timer, getattr(
                        self, 'step_delay', STEP_DELAY) - length)
            elif t == 'enrage':
                self.float_on(ev['unit'], 'Enraged!', BAD, 30, dy=46)
            elif t == 'fall':
                n = self.unit_nodes.get(ev['unit'].uid)
                anim = self.animators.get(ev['unit'].uid)
                if anim and anim.clip('fall'):
                    anim.play('fall', hold=True)
                elif n:
                    n['icon'].run_action(Action.fade_to(0.25, 0.5))
            elif t == 'end' and ev['result'] == 'victory':
                for h in self.battle.living(self.battle.heroes):
                    anim = self.animators.get(h.uid)
                    if anim:
                        anim.play('victory', hold=True)
            elif t == 'wave':
                self.run_in()
                if ev['index'] > 0:
                    w, h = self.game.size
                    self.float_text('Wave {}'.format(ev['index'] + 1),
                                    (w / 2, h * 0.62), GOLD, 46, 1.4)
        self.finish_combo()

    def run_in(self):
        """At the start of each wave, heroes with a run animation run in
        from the left to their place; the fight waits until they arrive."""
        longest = 0.0
        for h in self.battle.living(self.battle.heroes):
            anim = self.animators.get(h.uid)
            if not anim or not anim.clip('enter'):
                continue
            length = anim.play('enter')
            node = self.unit_nodes[h.uid]['icon']
            x, y = node.position
            node.position = (x - RUN_IN_DISTANCE, y)
            node.run_action(Action.move_by(RUN_IN_DISTANCE, 0, length))
            longest = max(longest, length)
        if longest:
            self.timer = min(self.timer, getattr(
                self, 'step_delay', STEP_DELAY) - longest)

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
        if ev['source'] is attacker and index >= getattr(self, 'lunges', 0):
            self.lunge(attacker, delay)
            self.lunges = index + 1
        crit = ev['kind'] == 'crit'
        self.float_on(target, str(ev['amount']),
                      FLOAT_COLORS.get(ev['kind'], TEXT), 34 if crit else 28,
                      dx=index * HIT_SPREAD, delay=delay)
        self.shake(target, delay)
        # Hold the next turn until every hit has played.
        self.timer = min(self.timer, -delay)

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
        n['icon'].run_action(Action.sequence(
            Action.wait(delay), Action.move_by(step, 0, 0.06),
            Action.move_by(-step, 0, 0.08)))

    def refresh(self):
        b = self.battle
        self.title.text = 'Stage {}  ·  Wave {}/{}'.format(
            self.stage_id, b.wave_index + 1, b.wave_count)
        targets = []
        if self.mode == 'target' and self.pending and b.awaiting:
            targets = b.valid_targets(b.actor, self.pending)
        for n in self.unit_nodes.values():
            u = n['unit']
            frac = u.hp / u.max_hp
            n['hp'].set(frac, hp_color(frac))
            n['shield'].set(min(1.0, u.shield / u.max_hp))
            n['hp_text'].text = '{}/{}'.format(u.hp, u.max_hp)
            words = []
            for s in u.statuses:
                word = STATUS_WORDS.get(s['kind'])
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
        lines = b.log[-LOG_LINES:]
        for i, lab in enumerate(self.log_labels):
            idx = len(lines) - 1 - i
            lab.text = lines[idx][:56] if idx >= 0 else ''
            lab.color = TEXT if i == 0 else DIM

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
            desc = ab['desc']
            if ab_id == 'attack':
                desc = '80% {} to one enemy. Always available.'.format(
                    u.attack_stat.upper())
            paragraph(desc, cx - bw / 2 + 12, cy - bh * 0.08, bw - 24,
                      self.menu_layer, self.small - 2, DIM, gap=1.25)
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
        self.set_mode('idle')
        self.make_top_buttons()

    def toggle_speed(self):
        if not self.unlocked:
            return
        self.game.fast = not self.game.fast
        self.make_top_buttons()

    def retreat(self):
        self.game.show_home()

    # ------------------------------------------------------------ touch
    def touch(self, p):
        if self.summary is not None:
            if self.overlay is not None:
                self.game.show_home()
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
                 delay=0.0):
        n = self.unit_nodes.get(unit.uid)
        if not n:
            return
        cx, cy = n['center']
        self.float_text(text, (cx - 60 + dx, cy + dy), color, size, duration,
                        delay)

    def float_text(self, text, pos, color, size, duration=0.9, delay=0.0):
        n = label(text, (pos[0], pos[1] + 10), self.game, size, color,
                  bold=True)
        n.z_position = 5
        steps = []
        if delay > 0:
            n.alpha = 0.0
            steps += [Action.wait(delay), Action.fade_to(1.0, 0.01)]
        steps += [Action.group(Action.move_by(0, 60, duration),
                               Action.fade_to(0, duration)),
                  Action.remove()]
        n.run_action(Action.sequence(*steps))

    def shake(self, unit, delay=0.0):
        n = self.unit_nodes.get(unit.uid)
        if n:
            n['icon'].run_action(Action.sequence(
                Action.wait(delay),
                Action.move_by(6, 0, 0.04), Action.move_by(-12, 0, 0.08),
                Action.move_by(6, 0, 0.04)))

    def show_result(self):
        g = self.game
        w, h = g.size
        s = self.summary
        self.overlay = rect((w / 2, h / 2), (w, h), '#000000', g)
        self.overlay.alpha = 0.78
        self.overlay.z_position = 10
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
            nodes.append(label('+{} EXP for each hero'.format(s['exp']),
                               (w / 2, y), g, 22, TEXT))
            y -= 36
            for hid, lv, unlocks in s['levels']:
                text = '{} reached level {}'.format(short_name(hid), lv)
                if unlocks:
                    text += ': learned ' + ', '.join(unlocks)
                nodes.append(label(text, (w / 2, y), g, 20,
                                   GOLD if unlocks else TEXT))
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
        nodes.append(label('Tap anywhere to continue', (w / 2, y - 24), g,
                           20, DIM))
        for n in nodes:
            n.z_position = 11
