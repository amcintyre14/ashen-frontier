# Sprite sheet prompt template (ChatGPT)

Every animation uses the same sheet format, so every sheet lines up with the
others and goes into the game the same way.

## Before the first animation: make a master reference

Ask ChatGPT once for a single image of the hero standing in their ready pose,
facing right, on a fully transparent background, full body with space around
them. Keep that image and **attach the same file to every animation request**.
It is what keeps the character's look and size the same from sheet to sheet.
Use a new chat for each animation, so earlier sheets don't steer the new one.

## The template

Copy everything in the box, fill in the four [brackets], and attach the master
reference image.

```
Create a sprite sheet animation of the character in the attached reference
image.

ANIMATION: [name, e.g. normal attack]
TYPE: [LOOP or ONE-SHOT]

SHEET FORMAT (follow exactly)
- Exactly 30 frames, in a grid of 6 columns x 5 rows, read left to right,
  top to bottom. No more, no fewer.
- Every cell the same size, evenly spaced, in one straight grid.
- Fully transparent background. No white, no haze, no floor, no shadow, no
  grid lines, no borders, no frame numbers, no text.
- The character, weapon and any effects must stay well inside their own
  cell. Nothing may touch the cell edge, cross into a neighbouring cell, or
  touch the image edge.

CHARACTER (identical in every frame)
- Exactly the design in the reference: same face, hair, armor, colors,
  weapon and shield, same proportions.
- Same scale in every frame and as the reference: when standing upright the
  character is about 75% of the cell's height.
- Facing right, the same 3/4 view as the reference.
- The character's body stays centered in its cell. The feet rest on the same
  line in every cell, a little above the bottom of the cell, unless the
  motion lifts them off the ground.

MOTION
- The character performs the motion IN PLACE. They never travel across the
  cell (the game moves them across the screen itself).
- Frames are evenly spaced in time; no sudden jumps between neighbouring
  frames.
- If TYPE is LOOP: frame 30 leads straight back into frame 1, so the motion
  repeats with no visible jump.
- If TYPE is ONE-SHOT: frame 1 and frame 30 are the standing ready pose from
  the reference, exactly.

[Describe the motion here: what happens, frame by frame or in phases.]
```

## Motion examples to paste into the last part

**Idle (LOOP)**
```
A calm battle-ready breathing idle. The chest rises and falls gently, the
shoulders and weapon sway very slightly. Feet stay planted on the line in
every frame. One full breath across the 30 frames.
```

**Run (LOOP)**
```
A running cycle in place, as if charging into battle: shield held up, weapon
lowered. Hips stay centered at the same height. One full stride (left step,
right step) across the 30 frames. Feet may leave the ground.
```

**Normal attack (ONE-SHOT)**
```
One weapon strike to the right. Frames 1-8 wind-up; frames 9-14 fast strike;
frame 15 is the moment of impact, at full reach; frames 16-18 follow-through;
frames 19-30 smooth recovery to the ready pose. Feet stay planted on the line.
A short slash streak on frames 10-16 is fine if it stays inside the cell.
```

**Getting hit (ONE-SHOT)**
```
A short flinch from a hit coming from the right: frames 1-6 the impact
pushes the upper body back, frames 7-12 hold the flinch, frames 13-30
recover to the ready pose. Feet stay planted.
```

**Fall (ONE-SHOT, ends on the ground)**
```
The character is defeated: staggers back, drops to the knees, and falls to
the ground by frame 24. Frames 24-30 lie still on the ground. (For this one
only, frame 30 is the fallen pose, not the ready pose.)
```

**Ability (ONE-SHOT)**
```
[Ability name]: [what it looks like]. Frame 15 is the key moment (the hit,
the spell going off, or the buff flashing). Frames 1 and 30 are the ready
pose. Feet stay planted unless the move is a jump.
```

## When a sheet comes back

Send it as is, with the hero's name and the animation. It gets checked
(frame count, spacing, size against the other animations, the loop seam and
the hit frame) before anything goes into the game.
