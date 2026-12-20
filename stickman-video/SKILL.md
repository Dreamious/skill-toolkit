---
name: stickman-video
description: Makes a finished, narrated STICKMAN (stick figure) animation video with zero credits: hand-drawn-looking stick characters that walk, point, shrug, think, celebrate and talk in sync with a free narration, rendered from code to MP4 with captions. 16:9 for YouTube or 9:16 for Shorts, Reels and TikTok, any language. Use it whenever someone asks for a stickman / stick figure / çöp adam video, a simple cartoon explainer, a "storytime" or psychology / money / history explainer with stick characters, even if they don't say "code" or "free". Not for realistic characters or AI-generated footage.
---

# Stickman Video (code-animated, no credits)

You make one finished MP4: a script told by stick figures on a paper background, a free neural voice, captions, all drawn and animated by code. No image or video model, no credits.

Pipeline: **customize (look + voice preview) → script + staging (user approves) → narration → scenes → stills check → render → deliver.**

Files in this skill:
- `scripts/tts.py` narration + `timeline.json` / `timeline.js` (scene and word timings)
- `scripts/to_hyperframes.py`, `scripts/to_remotion.py` hand the same scenes to HyperFrames or Remotion if the user picks one of those engines
- `scripts/render.py` renders `index.html` to MP4 + `captions.srt`, or `--stills` for checking
- `assets/template.html` scene template (paper look, captions, animation kit)
- `assets/stickman.js` the stick-figure rig: poses, faces, walking, talking, blinking

## 0. Setup (once)

```bash
python3 --version && ffmpeg -version | head -1
pip install edge-tts playwright && python3 -m playwright install chromium
```
Only if the user picks HyperFrames or Remotion as render engine: Node.js (22+ for HyperFrames) with npm, `node --version` to check; on a Mac `brew install node`.
If something can't be installed, say which command failed and stop. Never fake a render.

## 1. Customize first (every new video or series)

Before writing anything, ask the user how the video should look and sound. Ask in **one message**, in the user's language, as a numbered menu with a default marked for every item, so they can answer with a few numbers, describe something of their own, or say "default". Ask only what they haven't told you yet. If the project or series folder already has a `style.json`, show its choices in one line and ask "same style?" instead of the menu.

1. **Stick figure**: line colour (black · white · a brand colour), thickness (thin 5 · **normal 7** · bold 10), head (**outline** · filled), main character's name and look: none, glasses, spiky hair, cap, tie, bow, long hair, beard (accessories can be combined; cap/tie/bow use the accent colour). Second character if the story needs one.
2. **Background**: **paper** · whiteboard · chalkboard · notebook · blueprint · dark · one solid colour (hex).
3. **Font** for on-screen text: **hand-drawn** · clean · bold · serif · mono · their own font file (.ttf/.otf).
4. **Colours**: the background's built-in accents (**default**) or up to 4 brand hex codes.
5. **Voice**: language; female or male; tone (calm `-5%` · **natural** `+0%` · energetic `+10%` speed); deeper or brighter (pitch `-5Hz` / `+5Hz`). Offer 2–3 voice names for their language from `edge-tts --list-voices`.
6. **Captions**: **on, word-highlighted** · off.
7. **Format and length**: **9:16** (Shorts/Reels/TikTok) · 16:9 (YouTube); length (default 45 s). And the topic, if not given.

8. **Render engine** (same scenes, same result; only the tool that turns them into MP4 changes):
   - **Built-in (default)**: Python + Playwright + ffmpeg. Nothing else to install.
   - **HyperFrames** (HeyGen, open source, Apache-2.0, free for everyone): needs Node.js 22+. Adds the HyperFrames studio for previewing and editing on a timeline.
   - **Remotion** (React video framework): needs Node.js and npm. Adds Remotion Studio. Free for individuals, teams of up to 3 people and non-profits; bigger companies need a paid Remotion licence. Say this when the user picks it.

Then:
- Save the answers to `<project>/style.json` (plain JSON of the choices above) so the next episode can reuse them.
- Show a **look preview**: make a one-scene throwaway project with the chosen look and main character (`tts.py --engine none`, `render.py --stills`) and show the still. Also make a one-sentence voice sample with the chosen voice and give its path. Adjust until the user is happy; this is far cheaper than fixing a finished video.

How choices map to the files:
- Background + font: classes on the `<body>` tag, e.g. `<body class="bg-chalk font-hand">`. Classes: `bg-paper bg-whiteboard bg-chalk bg-notebook bg-blueprint bg-dark bg-solid` and `font-hand font-clean font-bold font-serif font-mono`. Captions off: add `no-cap`.
- Solid background or brand colours: override CSS variables in a `<style>` after the template's: `body{--bg:#…;--c1:#…;--c2:#…;--c3:#…;--c4:#…}`. Line colour: `--stroke`; thickness: `--stroke-w`.
- Own font: copy the file into the project, add `@font-face{font-family:"Brand";src:url("brand.ttf")}` and `body{--font:"Brand",sans-serif}`.
- Character look: on each `.stick`, `data-acc="glasses tie"`, `data-head="filled"`, `data-accent="#hex"`, `data-color="#hex"`. Keep the same look for the same character in every scene.
- Voice: `voice`, `rate`, `pitch` in `script.json`.
- Render engine: used in the render step below; record it in `style.json` as `"engine": "builtin" | "hyperframes" | "remotion"`.

## 2. Script and staging

Stickman videos work because they **act the idea out**. For every scene write three things: the narration (1–3 sentences, ≈2.6 words/second), the staging (who is on screen, what they do, which props), and the on-screen text (a few words or none). Show it as a table and **wait for approval before generating anything.**

Script rules:
- Scene 1 is a hook under 3 s of speech: a surprising claim, a relatable situation ("You open your laptop to work. Three hours later…") or a question. No greetings.
- Use a character with a name and a problem; let the viewer watch them make the mistake, then show the better way.
- Re-hook every 15–20 s with a turn ("But here's the catch…").
- End with the payoff and one short call to action.
- Write for the ear; spell numbers the way they're read. Facts must be right; flag anything the user should verify.

Staging rules:
- Every scene has motion in the first 0.5 s and a new beat every 2–3 s (pose change, entrance, prop pop, text).
- Change the pose on the word that carries the meaning (point on "this", shrug on "who knows", celebrate on the payoff).
- Two characters = conversation or contrast (wrong way vs right way, past vs future). Flip the second one with `data-flip` so they face each other.
- Props are simple line drawings in inline SVG with the same stroke (`stroke="var(--stroke)" stroke-width="7" fill="none" stroke-linecap="round" filter="url(#rough)"`): phone, laptop, coin stack, clock, bed, chair, door, arrow, heart, money bag, light bulb, speech bubble. One accent colour per prop at most.

## 3. Narration

Write `<project>/script.json`:
```json
{"voice": "en-US-AndrewMultilingualNeural", "rate": "+5%", "pitch": "+0Hz", "gap": 0.35,
 "scenes": [{"id": "s01", "text": "..."}, {"id": "s02", "text": "..."}]}
```
Run `python3 <skill>/scripts/tts.py <project>`. Voices: English `en-US-AndrewMultilingualNeural`, `en-US-AvaMultilingualNeural`; Turkish `tr-TR-AhmetNeural`, `tr-TR-EmelNeural`; all voices: `edge-tts --list-voices`. Shorts: `"rate": "+8%"`.
If edge-tts can't connect: on a Mac `--engine say` (`"voice": "Yelda"` Turkish, `"Samantha"` English); otherwise `--engine none` for silent timing, and tell the user the voice is missing.

## 4. Scenes

Copy `assets/template.html` to `<project>/index.html` **and** `assets/stickman.js` to `<project>/stickman.js`, apply the look from `style.json`, then replace the example scenes between the `SCENES` markers (keep the `<svg>` with the `rough` filter). One `<section class="scene" data-id="sNN">` per scene, ids matching `script.json`.

A stick figure:
```html
<div class="stick" style="left:20%;top:32%;height:50%"
     data-poses="walk@0 idle@1.4 point@2.1 shrug@4"
     data-faces="neutral@0 surprised@2.1 happy@4"
     data-move="0,0@0 420,0@1.4"
     data-talk data-flip data-color="#141414"></div>
```
- All times are **seconds from the scene start**. Read the scene's word timings in `timeline.json` and put pose and face changes on the right words.
- Poses: `idle wave point pointL think shrug present celebrate sad walk run jump sit scared facepalm`. Poses blend over 0.35 s. `walk`/`run` animate legs and arms; pair them with `data-move` so the figure actually travels. `sit` needs a chair or bench drawn under the hips.
- Faces: `neutral happy sad surprised angry smug`. Blinking is automatic.
- `data-talk`: mouth moves while the narrator speaks in that scene. Put it on the character who "says" the line.
- `data-move`: `x,y@time` keyframes in pixels of the 1920×1080 frame (or 1080×1920 in 9:16), eased between.
- `data-flip` mirrors the figure (face left). `height` sets size; keep feet on the `.ground` line (top + height ≈ ground top).
- Speech bubbles: `<div class="bubble a-pop" style="--d:.6s;left:..;top:..">Later…</div>`. Titles, numbers and counters use the kit from the template (`a-fadeUp`, `a-pop`, `a-slideL/R`, `a-grow`, `a-draw`, `data-count`); one `a-*` class per element, nest wrappers to combine.
- Never use timers, `Date`, `Math.random`, CDN fonts or scripts: the renderer seeks frame by frame, offline.
- In 9:16 keep characters in the middle band; the bottom 30 % is for captions and platform buttons.

## 5. Check, then render

1. `python3 <skill>/scripts/render.py <project> --format 9:16 --stills` and **look at every still** in `<project>/stills/`: limbs through text, figures floating above or sinking below the ground, text under captions, empty scenes. Fix and repeat.
2. Full render with the chosen engine (stills in step 1 always use the built-in renderer, whatever the engine):
   - Built-in: `python3 <skill>/scripts/render.py <project> --format 9:16` (or `16:9`). About 1–2 minutes per minute of video. Any `page:` error lines mean a scene script failed; fix and re-render.
   - HyperFrames: `python3 <skill>/scripts/to_hyperframes.py <project> --format 9:16 --render` → `video_9x16_hf.mp4`. Without `--render` it only builds `<project>/hyperframes_9x16/`; the user can open it with `npx hyperframes preview` there.
   - Remotion: `python3 <skill>/scripts/to_remotion.py <project> --format 9:16 --render` → `video_9x16_remotion.mp4` (first run installs npm packages). Without `--render` it builds `<project>/remotion_9x16/`; `npm install && npm run studio` there opens Remotion Studio.
   All three play the same `index.html` frame by frame, so a fix in the scenes applies to every engine. Captions file: `render.py` writes `captions.srt`; with the other engines run `python3 <skill>/scripts/render.py <project> --stills` once to get it too.
3. Pull 3–4 frames from the MP4 with ffmpeg and look at them; confirm the duration matches `timeline.json`.

Live preview: open `index.html` in a browser after `tts.py` ran, press Space.

## 6. Deliver

The MP4 path, `captions.srt`, and a ready-to-paste title, 2–3 line description (main keyword in the first sentence) and 3–5 hashtags in the video's language. Name any facts the user should double-check.

For a series, `style.json` is the channel's house style (same character, background, colours, voice): copy it into each new episode and skip the menu.
