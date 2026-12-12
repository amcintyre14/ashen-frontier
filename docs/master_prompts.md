# ChatGPT master prompts

These are generic masters for any hero. To use one, paste it to Claude and
name the hero; Claude fills in every `[BRACKETED]` slot from the hero's data
(`data/heroes.json`, abilities, existing concept art) and the standards below,
and hands back a prompt ready for ChatGPT. Text outside the slots never
changes, so every hero comes out in the same format, size and style.

Workflow per hero: concept art first (new chat), then each animation in its
own new chat with the concept art attached.

## Standards applied when tailoring

- **Women:** always use this BODY block word for word:
  An adult woman in her mid-20s, about 5'7" (170 cm), around 7.5 heads tall.
  Slim, athletic, toned build with ideal, balanced proportions: natural
  feminine curves, a defined waist, toned arms and strong legs. Bust no
  larger than a D-cup, in proportion with her frame. Upright, confident
  posture. Realistic heroic proportions, not exaggerated or stylized. Outfit
  fits her well and is practical adventuring gear, fully covering and not
  revealing.
- **Men:** age, height and build to suit the hero (e.g. a Gladiator is broad
  and heavily muscled, a Bard lean and nimble).
- Each hero's palette avoids the main colors of the other heroes in the
  roster, so they stay distinct side by side.
- Names and designs are original, never from Final Fantasy.

---

## Concept art (master)

```
Create full-body character concept art of an original fantasy RPG hero. This image will be the reference for in-game sprite animations, so follow the FORMAT rules exactly.

FORMAT (follow exactly)
- One character only, shown full body from the top of the head (or hat) to the soles of the feet. Nothing cropped.
- 100% transparent background (PNG with alpha). Every pixel outside the character is fully transparent: no white, no off-white, no colored backdrop, no haze, no vignette, no floor, no ground shadow, no text, no logo, no watermark.
- No glow, aura, bloom, sparkles or light rays spreading into the background. Any magic light stays small and tight around its source, with a crisp edge.
- A clean, crisp outline around the whole figure.
- Pose: standing at rest, facing RIGHT in a 3/4 view, weight balanced, both feet flat on the ground, weapon held low and close to the body.
- The figure fills about 85% of the image height, with empty space all around it.

STYLE (same for every hero)
- Painterly dark-fantasy RPG character art, detailed but readable, clean silhouette, soft lighting on the character only, rich textures on cloth, leather and metal.
- Readable as a small sprite: clear shapes, no tiny clutter. No long flowing ribbons, scarves or capes, no trailing sleeves, no floor-length robes. Skirts, coats and robes end no lower than mid-calf, so the legs stay visible.

BODY
[BODY]

CHARACTER
- Name: [NAME], "[EPITHET]"
- Role: [CLASS AND FIGHTING STYLE]
- Personality and expression: [PERSONALITY AND EXPRESSION]
- Head and face: [HEAD AND FACE]
- Upper body: [UPPER BODY]
- Hands and arms: [HANDS AND ARMS]
- Weapon and off-hand: [WEAPON AND OFF-HAND]
- Magic or effect: [MAGIC OR EFFECT, OR "none"]
- Waist and legs: [WAIST AND LEGS]
- Feet: [FEET]
- Color palette: [COLOR PALETTE AND COLORS TO AVOID]

The character must be completely original and must not resemble any existing character from Final Fantasy or any other game.
```

---

## Idle animation (master)

Attach the hero's concept art.

```
Create a sprite sheet animation of the character in the attached reference image.

ANIMATION: idle
TYPE: LOOP

SHEET FORMAT (follow exactly)
- Exactly 30 frames, in a grid of 6 columns x 5 rows, read left to right, top to bottom. No more, no fewer.
- Every cell the same size, evenly spaced, in one straight grid.
- 100% transparent background (PNG with alpha). Every pixel outside the character is fully transparent: no white, no off-white, no haze, no glow spreading into the background, no floor, no shadow, no grid lines, no borders, no frame numbers, no text.
- Any glow or magic light stays small and tight around its source, with a crisp edge.

SIZE AND SPACING (follow exactly)
- The character is about 70% of the cell's height, from the top of the head (or hat) to the soles of the feet.
- In EVERY cell, including the bottom row, leave clear empty space above the head and below the feet. Nothing may touch the cell edge, cross into a neighbouring cell, or touch the edge of the image.
- Same scale in every frame.

CHARACTER (identical in every frame)
- Exactly the design in the reference: same face, hair, body and proportions, outfit, colors, weapon and accessories: [KEY DESIGN ITEMS].
- Facing RIGHT, the same 3/4 view as the reference.
- The body stays centered in its cell. The feet rest on the same line in every cell, a little above the bottom of the cell, and both feet stay planted the whole time.

MOTION
- The character performs the motion IN PLACE and never travels across the cell.
- Frames are evenly spaced in time; no sudden jumps between neighbouring frames.
- LOOP: frame 30 flows straight back into frame 1 with no visible jump. Frame 30 looks almost identical to frame 1. Every movement goes out and comes back; nothing keeps drifting in one direction over the sheet.

A relaxed ready stance: [ATTITUDE]. All movement is small, slow and smooth.
- Frames 1-15: slow breath in. Chest and shoulders rise slightly and the head lifts a touch.
- Frames 16-30: slow breath out. Chest, shoulders and head settle back exactly to how they look in frame 1.
- The [WEAPON] stays [WEAPON POSITION] and only bobs gently with the breathing.
- [PERSONAL TOUCHES: one or two small movements or effects that return to their start by frame 30]
- Hair, cape, cloth and anything worn on the back move only with the breathing; they do not swing or flap.
- Frame 30 must flow straight back into frame 1 with no jump.
```

---

## Battle stance animation (master)

The looping combat-ready pose a hero holds in battle while waiting for a
turn (the relaxed idle is for menus and the profile). Attach the hero's
concept art. Later animations that start and end in battle (attack, cast,
hit) start and end in this stance.

```
Create a sprite sheet animation of the character in the attached reference image.

ANIMATION: battle stance
TYPE: LOOP

SHEET FORMAT (follow exactly)
- Exactly 30 frames, in a grid of 6 columns x 5 rows, read left to right, top to bottom. No more, no fewer.
- Every cell the same size, evenly spaced, in one straight grid.
- 100% transparent background (PNG with alpha). Every pixel outside the character is fully transparent: no white, no off-white, no haze, no glow spreading into the background, no floor, no shadow, no grid lines, no borders, no frame numbers, no text.
- Any glow or magic light stays small and tight around its source, with a crisp edge.

SIZE AND SPACING (follow exactly)
- The character is about 70% of the cell's height, from the top of the head (or hat) to the soles of the feet, measured as in the reference (the stance makes them a little shorter; keep the same scale, do not enlarge them to fill the height).
- In EVERY cell, including the bottom row, leave clear empty space above the head, below the feet and on both sides, including around the weapon. Nothing may touch the cell edge, cross into a neighbouring cell, or touch the edge of the image.
- Same scale in every frame.

CHARACTER (identical in every frame)
- Exactly the design in the reference: same face, hair, body and proportions, outfit, colors, weapon and accessories: [KEY DESIGN ITEMS].
- Only the pose changes from the reference: the character is now in the battle stance described below, held the same way in every frame.
- Facing RIGHT, the same 3/4 view as the reference, looking ahead at an enemy on the right.
- The body stays centered in its cell. The feet rest on the same line in every cell, a little above the bottom of the cell, and both feet stay planted in the same spot the whole time.

THE STANCE (the same in every frame)
- Attitude: [FIGHTING ATTITUDE].
- Feet and body: [STANCE].
- Weapon: [WEAPON GUARD].
- Off-hand: [OFF-HAND].

MOTION
- The character performs the motion IN PLACE and never travels across the cell.
- Frames are evenly spaced in time; no sudden jumps between neighbouring frames.
- LOOP: frame 30 flows straight back into frame 1 with no visible jump. Frame 30 looks almost identical to frame 1. Every movement goes out and comes back; nothing keeps drifting in one direction over the sheet.

Alert and ready, with a steady fighting rhythm: two quick breaths per loop. All movement is small and smooth; the stance itself never changes.
- Frames 1-8: the body sinks slightly as the knees flex a touch; shoulders drop a little on the breath out.
- Frames 9-15: the body rises back to exactly the frame 1 position on the breath in.
- Frames 16-23: the same small sink again.
- Frames 24-30: the same rise again, ending exactly as frame 1.
- The weapon and off-hand stay in their guard positions and only move with the body's gentle bob.
- [PERSONAL TOUCHES: one or two small movements or effects that return to their start by frame 30]
- Hair, cape, cloth and anything worn on the back move only with the bob; they do not swing or flap.
- Frame 30 must flow straight back into frame 1 with no jump.
```
