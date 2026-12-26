"""Hero sprite animations.

A hero with a "sprites" entry in data/heroes.json uses the frames in
assets/heroes/<set>/ (made by tools/slice_sprites.py). Heroes without one
keep their emoji icon, so new art can be added one hero at a time.
"""
import json
import os

from scene import LabelNode, SpriteNode, Texture

from engine.data import load

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_FPS = 15
FPS = {'idle': 12,                 # 30 frames: one slow breath, 2.5 s
       'run': 24,                  # 30 frames: one stride cycle in 1.25 s
       'attack': 30}               # 30 frames: a one-second sword strike
RUN_IN_DISTANCE = 220              # points a hero runs in from, each wave

_sets = {}


def load_texture(path):
    """Load a frame from its bytes, not by name: Pythonista caches images by
    file name, which could show an old frame after the art is replaced."""
    try:
        import ui
        with open(path, 'rb') as f:
            return Texture(ui.Image.from_data(f.read()))
    except ImportError:            # tests, off the iPad
        return Texture(path)


class SpriteSet:
    """Textures for one hero, loaded on first use."""

    def __init__(self, set_name):
        self.dir = os.path.join(ROOT, 'assets', 'heroes', set_name)
        with open(os.path.join(self.dir, 'sprites.json')) as f:
            meta = json.load(f)
        self.frame_size = meta['frame_size']
        self.counts = {k: v['frames'] for k, v in meta['anims'].items()}
        self.files = {k: v.get('file', k + '_{:02d}.png')
                      for k, v in meta['anims'].items()}
        self.modes = {k: v.get('mode') for k, v in meta['anims'].items()}
        self.sizes = {k: v.get('size', self.frame_size)
                      for k, v in meta['anims'].items()}
        self.hits = {k: v.get('hit') for k, v in meta['anims'].items()}
        self._textures = {}

    def preload(self):
        for anim in self.counts:
            self.frames(anim)

    def frames(self, anim):
        if anim not in self._textures:
            frames = [load_texture(os.path.join(self.dir,
                                                self.files[anim].format(i)))
                      for i in range(self.counts.get(anim, 0))]
            if self.modes.get(anim) == 'pingpong' and len(frames) > 2:
                frames = frames + frames[-2:0:-1]   # 0..n-1, then back to 1
            self._textures[anim] = frames
        return self._textures[anim]


def sprite_info(hero_id):
    """The hero's 'sprites' entry, or None if they use an emoji icon."""
    hero = load('heroes').get(hero_id)
    return hero.get('sprites') if hero else None


def sprite_set(hero_id):
    info = sprite_info(hero_id)
    if not info:
        return None
    name = info['set']
    if name not in _sets:
        try:
            _sets[name] = SpriteSet(name)
        except (OSError, ValueError):
            _sets[name] = None      # art missing: fall back to the emoji
    return _sets[name]


class Animator:
    """Plays a hero's animations on a SpriteNode.

    play() runs a list of clips once (or loops the last one) and then
    returns to the hero's idle loop, unless told to hold the last frame.
    """

    def __init__(self, hero_id, node, k=1.0):
        self.info = sprite_info(hero_id)
        self.sset = sprite_set(hero_id)
        self.node = node
        self.k = k                     # screen points per sheet pixel
        self.speed = 1.0
        self.run_left = None           # seconds left on a timed loop
        self.run_speed = 1.0
        self.run_then = None
        self.queue = []
        self.frames = []
        self.index = 0
        self.t = 0.0
        self.fps = DEFAULT_FPS
        self.loop = False
        self.hold = False
        self.base = None
        self.idle()

    # ---- clips
    def clip(self, role):
        """Resolve a role ('attack', 'hurt', an ability id...) to clips."""
        spec = self.info.get('abilities', {}).get(role) or self.info.get(role)
        if spec is None:
            return []
        return spec if isinstance(spec, list) else [spec]

    def _frames_for(self, clip):
        if isinstance(clip, dict):        # {"anim": "fall", "from": 0, "to": 3}
            frames = self.sset.frames(clip['anim'])
            return frames[clip.get('from', 0):clip.get('to', len(frames))], \
                clip['anim']
        return self.sset.frames(clip), clip

    # ---- control
    def idle(self):
        self.set_base(self.info.get('idle', 'idle'))

    def set_base(self, anim):
        """The looping animation to return to (idle, or ready on his turn).
        Calling it again with the loop that is already playing does nothing,
        so the loop keeps running smoothly."""
        if anim == self.base and self.frames:
            return
        self.base = anim
        if not self.queue and not self.hold and (self.loop or not self.frames):
            self._start(anim, loop=True)

    @property
    def running(self):
        return self.run_left is not None

    def run_for(self, role, seconds, speed=1.0, then=None):
        """Loop a role (e.g. the run) for a set time, then go back to the
        base loop and call `then`."""
        clips = self.clip(role)
        if not clips:
            return
        self.queue, self.hold = [], False
        self._start(clips[0], loop=True)
        self.run_left = max(0.0, seconds)
        self.run_speed = speed
        self.run_then = then

    def timing(self, role):
        """(length, hit time) in seconds at normal speed for a role, or None
        if the hero has no animation for it. hit = when the blow lands."""
        clips = self.clip(role)
        if not clips:
            return None
        length, hit = 0.0, None
        for c in clips:
            frames, name = self._frames_for(c)
            fps = float(FPS.get(name, DEFAULT_FPS))
            if hit is None and self.sset.hits.get(name) is not None:
                hit = length + self.sset.hits[name] / fps
            length += len(frames) / fps
        return length, (hit if hit is not None else length * 0.5)

    def play(self, role, hold=False):
        clips = self.clip(role)
        if not clips:
            return 0.0
        self.queue = list(clips)
        self.hold = hold
        self.run_left = None
        duration = 0.0
        for c in clips:
            frames, name = self._frames_for(c)
            duration += len(frames) / float(FPS.get(name, DEFAULT_FPS))
        self._next()
        return duration / self.speed

    def pose_end(self, role):
        """Show the last frame of a role at once (a fallen hero after a
        screen rebuild)."""
        clips = self.clip(role)
        if not clips:
            return
        frames, name = self._frames_for(clips[-1])
        if frames:
            self.queue, self.hold, self.loop = [], True, False
            self.frames, self.index = frames, len(frames) - 1
            self.node.texture = frames[-1]

    @property
    def busy(self):
        """True while a one-off animation (not a loop) is playing."""
        return bool(self.queue) or (not self.loop and not self.hold)

    def _start(self, clip, loop):
        frames, name = self._frames_for(clip)
        if not frames:
            return
        self.frames = frames
        self.fps = FPS.get(name, DEFAULT_FPS)
        w, h = self.sset.sizes.get(name, self.sset.frame_size)
        self.node.size = (w * self.k, h * self.k)
        self.index = 0
        self.t = 0.0
        self.loop = loop
        self.node.texture = frames[0]

    def _next(self):
        if self.queue:
            self._start(self.queue.pop(0), loop=False)
        elif self.hold:
            self.loop = False             # stay on the last frame
        else:
            self._start(self.base, loop=True)

    def update(self, dt):
        if not self.frames:
            return
        rate = self.speed
        if self.run_left is not None:
            rate *= self.run_speed
            self.run_left -= dt
            if self.run_left <= 0:
                then, self.run_left, self.run_then = self.run_then, None, None
                self._start(self.base, loop=True)
                if then:
                    then()
                return
        self.t += dt * rate
        step = 1.0 / self.fps
        while self.t >= step:
            self.t -= step
            if self.index + 1 < len(self.frames):
                self.index += 1
            elif self.loop:
                self.index = 0
            else:
                if self.queue or not self.hold:
                    self._next()
                return
            self.node.texture = self.frames[self.index]


def hero_figure(parent, hero_id, feet, height):
    """A hero's sprite standing on `feet` (x, y), or their emoji if they have
    no art. Returns (node, animator-or-None)."""
    sset = sprite_set(hero_id)
    if sset is None:
        hero = load('heroes')[hero_id]
        node = LabelNode(hero['icon'], font=('Helvetica', height * 0.6),
                         position=(feet[0], feet[1] + height * 0.42),
                         parent=parent)
        return node, None
    fw, fh = sset.frame_size
    height *= sprite_info(hero_id).get('scale', 1.0)
    scale = height / float(fh)
    node = SpriteNode(sset.frames(sprite_info(hero_id).get('idle', 'idle'))[0],
                      position=feet, parent=parent)
    node.anchor_point = (0.5, 0.0)
    node.size = (fw * scale, fh * scale)
    return node, Animator(hero_id, node, k=scale)


def hero_portrait(parent, hero_id, center, side):
    """Draw a hero's square portrait art, if it has one. Returns the node,
    or None so the caller can fall back to the animated figure."""
    rel = load('heroes')[hero_id].get('portrait')
    if not rel:
        return None
    path = os.path.join(ROOT, 'assets', 'heroes', rel)
    if not os.path.exists(path):
        return None
    node = SpriteNode(load_texture(path), position=center, parent=parent)
    node.size = (side, side)
    return node


STONE_FILL = '#1d1a28'     # inside of a soul stone badge
STONE_BORDER = 0.10        # border width as a share of the badge


def stone_badge(parent, hero_id, center, size):
    """A hero's soul stone: a gem (a square turned 45 degrees) in the
    hero's rarity colour with their portrait inside, or their emoji until
    they have portrait art. size is the badge's full width."""
    import math
    hero = load('heroes')[hero_id]
    color = load('rarities')[hero['rarity']]['color']
    side = size / math.sqrt(2)
    outer = SpriteNode(color=color, size=(side, side), position=center,
                       parent=parent)
    outer.rotation = math.pi / 4
    inner_side = side * (1 - 2 * STONE_BORDER)
    inner = SpriteNode(color=STONE_FILL, size=(inner_side, inner_side),
                       position=center, parent=parent)
    inner.rotation = math.pi / 4
    face = inner_side * 0.68
    if hero_portrait(parent, hero_id, center, face) is None:
        icon = LabelNode(hero['icon'], font=('Helvetica', face * 0.8),
                         position=center, parent=parent)
        icon.color = 'white'
    return outer


ANY_STONE = '#c9c3dd'      # a soul stone for a hero you pick


def any_stone_badge(parent, center, size):
    """A soul stone that will go to a hero you pick when you claim it: a
    plain gem with a question mark."""
    import math
    from .widgets import label
    side = size / math.sqrt(2)
    outer = SpriteNode(color=ANY_STONE, size=(side, side), position=center,
                       parent=parent)
    outer.rotation = math.pi / 4
    inner_side = side * (1 - 2 * STONE_BORDER)
    inner = SpriteNode(color=STONE_FILL, size=(inner_side, inner_side),
                       position=center, parent=parent)
    inner.rotation = math.pi / 4
    label('?', center, parent, max(9, int(inner_side * 0.7)), ANY_STONE,
          bold=True)
    return outer


def stone_count(parent, hero_id, left, y, size, text, color, font):
    """A stone badge with text after it (e.g. '15 / 50'), starting at x =
    left. Returns the x where it ends."""
    from .widgets import label
    if hero_id is None:             # a stone for a hero you pick
        any_stone_badge(parent, (left + size / 2, y), size)
    else:
        stone_badge(parent, hero_id, (left + size / 2, y), size)
    label(text, (left + size + 6, y), parent, font, color, anchor=(0, 0.5))
    return left + size + 6 + len(text) * font * 0.55


BG_DIM = 0.30            # dark veil if data/backgrounds.json has no value
BG_TOP_SHADE = 0.35      # extra shade behind the title and top buttons


def stage_background(parent, stage_id, size):
    """Cover the screen with the stage's background art, if it has one.
    The image is scaled to fill the screen (edges may be cropped) and the
    bottom is hidden behind the battle log anyway."""
    path = os.path.join(ROOT, 'assets', 'backgrounds', stage_id + '.jpg')
    if not os.path.exists(path):
        return None
    tex = load_texture(path)
    w, h = size
    iw, ih = tex.size
    k = max(w / float(iw), h / float(ih))
    node = SpriteNode(tex, position=(w / 2, h / 2), parent=parent)
    node.size = (iw * k, ih * k)
    veil = SpriteNode(color='#000000', size=(w, h), position=(w / 2, h / 2),
                      parent=parent)
    veil.alpha = load('backgrounds').get(stage_id, BG_DIM)
    # solid shade behind the title row, fading out below it in steps
    solid, fade, steps = 80, 60, 6
    band = SpriteNode(color='#000000', size=(w, solid),
                      position=(w / 2, h - solid / 2), parent=parent)
    band.alpha = BG_TOP_SHADE
    for i in range(steps):
        step = fade / float(steps)
        n = SpriteNode(color='#000000', size=(w, step),
                       position=(w / 2, h - solid - step * (i + 0.5)),
                       parent=parent)
        n.alpha = BG_TOP_SHADE * (1 - (i + 1) / float(steps + 1))
    return node
