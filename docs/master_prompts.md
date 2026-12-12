# ChatGPT master prompts

Paste these into ChatGPT, filling in only the `[bracketed]` parts. Everything
else stays word for word, so every hero comes out in the same format, size
and style.

Workflow per hero:

1. New chat: paste the **concept art** prompt. Keep the image you like.
2. New chat for each animation: attach that concept art and paste the
   animation prompt. A fresh chat keeps earlier sheets from steering it.
3. Send the sheet over; it gets sliced into `assets/heroes/<hero>/`.

Why the concept art matters: ChatGPT copies the reference closely, including
its background and lighting. A glow or haze around the hero in the concept
art turns up as a white haze on the sheet (that is what happened with Mira),
so the concept prompt forbids anything outside the figure.

---

## 1. Concept art (master)

```
Create full-body character concept art of an original fantasy RPG hero. This image will be the reference for in-game sprite animations, so follow the FORMAT rules exactly.

FORMAT (follow exactly)
- One character only, shown full body from the top of the head (or hat) to the soles of the feet. Nothing cropped.
- 100% transparent background (PNG with alpha). Every pixel outside the character is fully transparent: no white, no off-white, no colored backdrop, no haze, no vignette, no floor, no ground shadow, no text, no logo, no watermark.
- No glow, aura, bloom, sparkles or light rays spreading into the background. Any magic light (flames, glowing crystals, holy light) stays small and tight around its source, with a crisp edge.
- A clean, crisp outline around the whole figure.
- Pose: standing at rest, facing RIGHT in a 3/4 view, weight balanced, both feet flat on the ground, weapon held low and close to the body.
- The figure fills about 85% of the image height, with empty space all around it.

STYLE (same for every hero)
- Painterly dark-fantasy RPG character art, detailed but readable, clean silhouette, soft lighting on the character only, rich textures on cloth, leather and metal.
- Readable as a small sprite: clear shapes, no tiny clutter. No long flowing ribbons, scarves or capes, no trailing sleeves, no floor-length robes. Skirts, coats and robes end no lower than mid-calf, so the legs stay visible.

BODY
[For a woman, keep this block exactly:]
- An adult woman in her mid-20s, about 5'7" (170 cm), around 7.5 heads tall.
- Slim, athletic, toned build with ideal, balanced proportions: natural feminine curves, a defined waist, toned arms and strong legs.
- Bust no larger than a D-cup, in proportion with her frame.
- Upright, confident posture. Realistic heroic proportions, not exaggerated or stylized.
- Outfit fits her well and is practical adventuring gear, fully covering and not revealing.
[For a man, replace the block with: age, height, build, e.g. "A man in his
late 20s, about 5'10", lean and nimble" or "about 6'3", broad and heavily
muscled".]

CHARACTER
- Name: [name], "[epithet]"
- Role: [class and what they do in a fight, one or two sentences]
- Personality and expression: [e.g. calm and determined, gentle half-smile]
- Head and face: [hair color, length and style; eyes; skin; headwear or "no hat or hood"]
- Upper body: [shirt, armor, mantle or cape (short), clasps, emblems]
- Hands and arms: [gloves, bracers, sleeves]
- Weapon and off-hand: [what, what it looks like, which hand, how it is held]
- Magic or effect (optional): [e.g. a small flame in the left palm; keep it small]
- Waist and legs: [belt, pouches, skirt/coat length (no lower than mid-calf), trousers]
- Feet: [boots]
- Color palette: [3-5 main colors, plus colors to avoid so heroes stay distinct]

The character must be completely original and must not resemble any existing character from Final Fantasy or any other game.
```

---

## 2. Idle animation (master)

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
- Exactly the design in the reference: same face, hair, body and proportions, outfit, colors, weapon and accessories: [list the key items, e.g. "green hat with pheasant feather, fiddle on his back, shortbow, quiver"].
- Facing RIGHT, the same 3/4 view as the reference.
- The body stays centered in its cell. The feet rest on the same line in every cell, a little above the bottom of the cell, and both feet stay planted the whole time.

MOTION
- The character performs the motion IN PLACE and never travels across the cell.
- Frames are evenly spaced in time; no sudden jumps between neighbouring frames.
- LOOP: frame 30 flows straight back into frame 1 with no visible jump. Frame 30 looks almost identical to frame 1. Every movement goes out and comes back; nothing keeps drifting in one direction over the sheet.

A relaxed ready stance: [one line of attitude, e.g. "a healer quietly keeping watch over her companions"]. All movement is small, slow and smooth.
- Frames 1-15: slow breath in. Chest and shoulders rise slightly and the head lifts a touch.
- Frames 16-30: slow breath out. Chest, shoulders and head settle back exactly to how they look in frame 1.
- The [weapon] stays [where it is held, e.g. "lowered in her right hand, angled toward the ground"] and only bobs gently with the breathing.
- [One or two small personal touches that also return to the start, e.g. "the flame in her palm flickers", "two light finger taps around frames 8 and 23", "the pendant's light brightens on the breath in and softens on the breath out".]
- Hair, cape, cloth and anything worn on the back move only with the breathing; they do not swing or flap.
- Frame 30 must flow straight back into frame 1 with no jump.
```
