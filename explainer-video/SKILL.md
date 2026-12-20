---
name: explainer-video
description: Makes a finished, narrated, faceless EXPLAINER video ("why does X happen", "how does X work", "what is X", facts, science, money, history) with zero credits, by writing animated HTML scenes in code and rendering them to MP4 with free narration and burned-in captions. 16:9 for YouTube or 9:16 for Shorts, Reels and TikTok, in any language. Use it whenever someone asks for an explainer, a faceless channel video, an educational short, an animated fact video or "a video that explains…", even if they never say "code" or "free". Not for talking-head videos, ads with real footage, or AI-generated cinematic clips.
---

# Explainer Video (code-animated, no credits)

You produce one finished MP4: a tight script, a free neural voice, motion-graphics scenes you write as HTML/CSS/SVG, and captions. Nothing is paid for; every frame comes from code you write.

Pipeline: **customize (look + voice preview) → script (user approves) → narration → scenes → stills check → render → deliver.**

Files in this skill:
- `scripts/tts.py` makes the narration and `timeline.json` / `timeline.js` (scene timings, word timings)
- `scripts/to_hyperframes.py`, `scripts/to_remotion.py` hand the same scenes to HyperFrames or Remotion if the user picks one of those engines
- `scripts/render.py` renders `index.html` to MP4 + `captions.srt`, or stills for checking
- `assets/template.html` the scene template with the animation kit. Copy it, never edit it in place

## 0. Setup (once)

Check before anything else and install only what is missing:
```bash
python3 --version && ffmpeg -version | head -1
pip install edge-tts playwright && python3 -m playwright install chromium
```
Only if the user picks HyperFrames or Remotion as render engine: Node.js (22+ for HyperFrames) with npm, `node --version` to check; on a Mac `brew install node`.
If the user can't install, say exactly which command failed and stop; do not fake a render.

## 1. Customize first (every new video or series)

Before writing anything, ask the user how the video should look and sound. Ask in **one message**, in the user's language, as a numbered menu with a default marked for every item, so they can answer with a few numbers, describe something of their own, or say "default". Ask only what they haven't told you yet. If the project or series folder already has a `style.json`, show its choices in one line and ask "same style?" instead of the menu.

1. **Visual style**: **motion graphics** (shapes, icons, numbers, charts) · diagram/infographic · minimal typography (big words only) · a reference they describe or upload (match its feel, don't copy it).
2. **Background**: **night** (dark navy gradient) · paper · neon (black) · deep blue · white · grid · one solid colour (hex).
3. **Font**: **clean** · bold · hand-drawn · serif · mono · their own font file (.ttf/.otf).
4. **Colours**: the background's built-in accents (**default**) or up to 4 brand hex codes.
5. **Voice**: language; female or male; tone (calm `-5%` · **natural** `+0%` · energetic `+10%` speed); deeper or brighter (pitch `-5Hz` / `+5Hz`). Offer 2–3 voice names for their language from `edge-tts --list-voices`.
6. **Captions**: **on, word-highlighted** · off.
7. **Format and length**: **9:16** (Shorts/Reels/TikTok) · 16:9 (YouTube); length (Shorts 35–60 s, long-form 3–8 min, default 45 s). And the topic plus the one question the video answers, if not given.

8. **Render engine** (same scenes, same result; only the tool that turns them into MP4 changes):
   - **Built-in (default)**: Python + Playwright + ffmpeg. Nothing else to install.
   - **HyperFrames** (HeyGen, open source, Apache-2.0, free for everyone): needs Node.js 22+. Adds the HyperFrames studio for previewing and editing on a timeline.
   - **Remotion** (React video framework): needs Node.js and npm. Adds Remotion Studio. Free for individuals, teams of up to 3 people and non-profits; bigger companies need a paid Remotion licence. Say this when the user picks it.

Then:
- Save the answers to `<project>/style.json` (plain JSON of the choices above) so the next episode can reuse them.
- Show a **look preview**: a one-scene throwaway project in the chosen look (`tts.py --engine none`, `render.py --stills`), and a one-sentence voice sample with the chosen voice. Adjust until the user is happy.

How choices map to the files:
- Background + font: classes on the `<body>` tag, e.g. `<body class="bg-paper font-bold">`. Classes: `bg-night bg-paper bg-neon bg-blue bg-white bg-grid bg-solid` and `font-clean font-bold font-hand font-serif font-mono`. Captions off: add `no-cap`.
- Solid background or brand colours: override variables in a `<style>` after the template's: `body{--bg:#…;--bg2:#…;--ink:#…;--c1:#…;--c2:#…;--c3:#…;--c4:#…}`. On light backgrounds set `--ink` dark.
- Own font: copy the file into the project, add `@font-face{font-family:"Brand";src:url("brand.ttf")}` and `body{--font:"Brand",sans-serif}`.
- Voice: `voice`, `rate`, `pitch` in `script.json`.
- Render engine: used in the render step below; record it in `style.json` as `"engine": "builtin" | "hyperframes" | "remotion"`.

## 2. Script — the part that decides whether anyone watches

Write it as scenes, one idea per scene, 1–3 sentences, roughly 6–12 seconds each (≈2.6 spoken words per second). Then show it as a table (scene id, narration, what's on screen) and **wait for approval before generating anything.**

Rules:
- **Scene 1 is the hook and is under 3 seconds of speech.** Open with the surprising claim, the number or the question, never with "In this video…" or a greeting.
- One concrete example beats three abstract ones. Use real numbers and name things.
- Re-hook every 15–20 s with a turn: "But here's the strange part…", "And that's where it breaks."
- End on the payoff plus one short call to action (follow, comment a word, watch part 2). No outro speech longer than 4 s.
- Write for the ear: short sentences, no brackets, no abbreviations, numbers written the way they should be read.
- Facts must be right. If a claim needs checking and you can search, search; otherwise soften it ("about", "most estimates say") and tell the user which lines to verify.

## 3. Narration

Create the project folder (anywhere the user wants, e.g. `./why-sky-blue/`), write `script.json`:
```json
{"voice": "en-US-AndrewMultilingualNeural", "rate": "+5%", "pitch": "+0Hz", "gap": 0.35,
 "scenes": [{"id": "s01", "text": "..."}, {"id": "s02", "text": "..."}]}
```
Run `python3 <skill>/scripts/tts.py <project>`.

Good free voices (edge-tts): English `en-US-AndrewMultilingualNeural`, `en-US-AvaMultilingualNeural`, `en-GB-RyanNeural`; Turkish `tr-TR-AhmetNeural`, `tr-TR-EmelNeural`; German `de-DE-ConradNeural`; Spanish `es-ES-AlvaroNeural`. List all: `edge-tts --list-voices`. For Shorts use `"rate": "+8%"`.
If edge-tts can't connect: on a Mac use `--engine say` with a system voice (`"voice": "Yelda"` Turkish, `"Samantha"` English); otherwise `--engine none` gives silent timing so you can still build and check the scenes, and tell the user the voice is missing.

Read the printed scene durations: they drive the animation timings in the next step.

## 4. Scenes

Copy `assets/template.html` to `<project>/index.html`, apply the look from `style.json`, and replace the example scenes between the `SCENES` markers. One `<section class="scene" data-id="sNN">` per scene, ids matching `script.json`. The template already handles scene switching, captions (word-highlighted), counters and preview.

How to animate (the only way that renders correctly):
- Add one animation class per element: `a-fadeUp`, `a-fadeIn`, `a-pop`, `a-slideL`, `a-slideR`, `a-grow` (bars), `a-draw` (SVG strokes; set `--len` to the path length), `a-float`, `a-spin`, `a-zoom`. To combine two, nest a wrapper element.
- Delay with `style="--d:1.2s"`, **relative to the scene start**. Time reveals to the narration: check the word timings for that scene in `timeline.json` and bring each visual in on the word that names it.
- Animated numbers: `<span data-count="51000" data-d="0.4" data-dur="1.5">0</span>`.
- Custom keyframes are fine (CSS `@keyframes` + `animation`), as long as they're CSS.
- Never use timers, `Date`, `Math.random`, video tags, or CDN fonts/scripts: the renderer seeks frame by frame, offline.

What good scenes look like:
- Every scene has motion in its first 0.5 s and something new at least every 2–3 s. A static slide with a voice over it is the most common failure.
- Show, don't caption: draw the thing (inline SVG shapes, arrows, simple icons, a map outline, a bar chart, a before/after split). Keep on-screen text to a few words that echo the key term; the captions already carry the sentence.
- One focal point per moment. Big type: the template's `.title`, `.big`, `.body` sizes are minimums.
- Keep everything inside `.stage`; in 9:16 the bottom 30 % is for captions and platform buttons.
- Vary layouts across scenes (centered statement, split comparison, list build-up, number reveal, diagram) so the video doesn't feel like one slide repeated.

## 5. Check, then render

1. `python3 <skill>/scripts/render.py <project> --format 9:16 --stills` and **look at every still** in `<project>/stills/`. Fix overflow, overlaps, text in the caption zone, empty scenes, unreadable contrast. Repeat until clean.
2. Full render with the chosen engine (stills in step 1 always use the built-in renderer, whatever the engine):
   - Built-in: `python3 <skill>/scripts/render.py <project> --format 9:16` (or `16:9`). About 1–2 minutes per minute of video. Any `page:` error lines mean a scene script failed; fix and re-render.
   - HyperFrames: `python3 <skill>/scripts/to_hyperframes.py <project> --format 9:16 --render` → `video_9x16_hf.mp4`. Without `--render` it only builds `<project>/hyperframes_9x16/`; the user can open it with `npx hyperframes preview` there.
   - Remotion: `python3 <skill>/scripts/to_remotion.py <project> --format 9:16 --render` → `video_9x16_remotion.mp4` (first run installs npm packages). Without `--render` it builds `<project>/remotion_9x16/`; `npm install && npm run studio` there opens Remotion Studio.
   All three play the same `index.html` frame by frame, so a fix in the scenes applies to every engine. Captions file: `render.py` writes `captions.srt`; with the other engines run `python3 <skill>/scripts/render.py <project> --stills` once to get it too.
3. Check the MP4: pull 3–4 frames with ffmpeg and look at them; confirm duration matches `timeline.json` total.

The user can preview live before rendering by opening `index.html` in a browser and pressing Space.

## 6. Deliver

Give the user: the MP4 path, `captions.srt` (upload it on YouTube as subtitles), and a ready-to-paste title, description (2–3 lines with the main keyword in the first sentence) and 3–5 hashtags in the video's language. Mention which facts, if any, they should double-check.

For a series, `style.json` is the channel's house style: copy it into each new episode and skip the menu.
