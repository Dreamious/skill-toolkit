---
name: short-clips
description: Turns a long talking video (podcast, interview, webinar, YouTube video, live stream, vlog) into ready-to-post vertical clips for Instagram Reels, TikTok and YouTube Shorts, or cleans up a whole 16:9 YouTube video, with zero credits and no API keys. Transcribes locally, picks the strongest moments, cuts silences and filler words, follows the speaker's face into 9:16, adds word-highlighted captions and a hook title, and writes post captions and hashtags. Use it whenever someone says "make Reels/Shorts/TikToks from this video", "cut clips", "repurpose my podcast", "add captions to my video", "remove the pauses", "edit my YouTube video", even if they never say "free" or "code". Not for making a video from nothing (use an explainer/stickman skill for that) or for AI-generated footage.
---

# Short Clips (Reels / TikTok / Shorts from a long video, no credits)

You turn the user's own footage into finished clips. Everything runs on their computer: free local speech-to-text, ffmpeg for cutting, OpenCV for following the face, libass for captions. **You** (Claude) do the part paid tools charge for: reading the transcript and choosing the moments worth posting.

Pipeline: **customize → transcribe → you propose clips (user picks) → preview stills → render → deliver with post text.**

Files in this skill:
- `scripts/transcribe.py` speech-to-text (faster-whisper) or import of an existing `.srt` → `transcript.json` + `transcript.txt`
- `scripts/make_clips.py` cuts, removes pauses and fillers, reframes, adds captions and hook → `clips/<id>.mp4` + `<id>.srt`, or preview stills

Two modes, same engine:
- **Clips mode (default)**: several 15–60 s vertical clips from one long video.
- **YouTube edit mode**: the whole video (or a long part) kept 16:9, with pauses and fillers removed, gentle zoom on cuts and captions. Set `"format": "16:9"` in `style.json` and make one clip that spans the part to keep.

## 0. Setup (once)

Check first and install only what is missing:
```bash
python3 --version && ffmpeg -version | head -1          # no ffmpeg on a Mac: brew install ffmpeg
python3 -m venv ~/.venvs/short-clips                    # own environment: system Pythons refuse pip install
~/.venvs/short-clips/bin/pip install faster-whisper "opencv-python-headless<5" numpy imageio-ffmpeg
```
Run both scripts with `~/.venvs/short-clips/bin/python` (on Windows `~/.venvs/short-clips/Scripts/python`) wherever this file says `python3`.
- `No matching distribution found for onnxruntime`: this Python is too new. Delete that venv and create it with an older Python; on a Mac `/usr/bin/python3 -m venv ~/.venvs/short-clips` works.
- Captions need an ffmpeg with libass. Homebrew's plain `ffmpeg` no longer has it; the script then uses the one that comes with `imageio-ffmpeg` by itself, so nothing else to install.
- OpenCV must be 4.x: version 5 dropped the face detector, and the script would fall back to a centre crop.
- The first transcription downloads the Whisper model once (`small` ≈ 470 MB). If that download is blocked, ask the user for the video's `.srt` (YouTube Studio → Subtitles → download) and use `--srt`.
If a step fails, say exactly which command failed and stop; never pretend a clip was rendered.

## 1. Customize first (new channel or series)

Before cutting anything, ask how the clips should look. Ask in **one message**, in the user's language, as a numbered menu with a **default** marked for each item, so they can answer with numbers, their own words, or "default". Ask only what they haven't said. If the project folder already has a `style.json`, show its choices in one line and ask "same style?" instead.

1. **Platform and format**: **9:16 clips** for Reels/TikTok/Shorts · 16:9 YouTube edit (whole video, cleaned up).
2. **Framing** (9:16 only): **follow the face** (crops around the speaker, best for one person on camera) · centre crop · full frame on a blurred background (best for two people side by side, screen recordings, slides).
3. **Captions font**: **Arial Black** (bold, the usual Reels look) · a font installed on their computer, by name · their own font file (.ttf/.otf).
4. **Captions colours**: text colour (**white**) and the colour of the word being spoken (**yellow #FFD84D**), outline colour (**black**), or a dark box behind the words instead of an outline.
5. **Captions layout**: words on screen at once (**3**; 1–2 feels fast and punchy, 5–6 calmer); position (**lower third**, middle, top); **UPPER CASE** or normal case; size (**normal** 78 · small 64 · big 92).
6. **Hook title** at the start: **on**, a 3–7 word title in a box for the first ~3 s · off. Box colour and text colour (**white box, dark text**).
7. **Editing**: cut pauses and filler words (**on**; how tight: **normal** 0.35 s · tight 0.2 s · loose 0.6 s); punch-in zoom on every cut (**on**).
8. **Clips**: how many (**3**), length (**20–45 s**; TikTok/Reels can go to 60–90 s), language of the video (**auto-detect**).

Then:
- Save the answers to `<project>/style.json`. Only the keys that differ from the defaults are needed:
```json
{
  "format": "9:16",
  "layout": "face",
  "cut_pauses": true, "max_pause": 0.35, "zoom": true,
  "caption": {"font": "Arial Black", "size": 78, "color": "#FFFFFF", "highlight": "#FFD84D",
              "outline": "#000000", "outline_w": 6, "y": 0.70, "words": 3, "upper": true, "box": false},
  "hook": {"show": true, "seconds": 2.8, "font": "Arial Black", "size": 70,
           "color": "#111111", "bg": "#FFFFFF", "y": 0.16}
}
```
  - `layout`: `face` · `center` · `blur`. `y` is the vertical position as a share of the height (0.5 = middle, 0.70 = lower third, 0.16 = top). `box: true` puts a dark box behind the words.
  - Own font file: copy it into `<project>/fonts/` and put its family name in `caption.font` (on a Mac, `fc-query -f '%{family[0]}' font.ttf` or Font Book shows the name). The hook uses the same font unless `hook.font` is set.
  - In 16:9 the script picks wide-frame caption sizes (64, 5 words, bottom) unless the style sets them.
- The **look preview** is the preview stills in step 4: show them before rendering and adjust the style until the user is happy.

## 2. Transcribe

```bash
python3 scripts/transcribe.py <video> <project> --language tr        # or en, de…; leave out to auto-detect
python3 scripts/transcribe.py <video> <project> --srt subtitles.srt --language tr  # use existing subtitles, no download
```
Use `--model medium` for better accuracy on a strong computer, `--model base` on a weak one. It writes `transcript.json` (every word with its time) and `transcript.txt` (lines like `[03:12.4 - 03:17.9] text`) for you to read.

## 3. Choose the clips (your job)

Read `transcript.txt` in full. Propose **more candidates than asked** (asked for 3 → offer 5), as a table: id, start–end, length, a hook title, and one sentence on why it would stop the scroll. Wait for the user to pick.

What makes a good clip:
- **It stands alone.** A stranger understands it with no context. It doesn't start with "and so", "as I said", or point to something on screen they can't see.
- **The first 2 seconds carry it.** Start on the strongest sentence: a bold claim, a number, a question, a confession, a mistake, a "nobody tells you this". If the setup is weak, start later; the hook title can carry the setup instead.
- **One idea, with a payoff.** End right after the punchline, answer or result, not on "so yeah". Cut at the end of a sentence.
- **Emotion or usefulness.** A story with tension, a strong opinion, a surprising fact, or a step the viewer can use today. Avoid greetings, sponsor reads and housekeeping.
- **Length**: 20–45 s is the safe range. Longer only if it keeps paying off.
- **Hook title**: 3–7 words, the promise or tension of the clip ("Why nobody buys your product", "I lost 40k doing this"), in the video's language. It must not repeat the first spoken sentence word for word.

Write the picks to `<project>/clips.json`, times in seconds from the source video:
```json
{"clips": [
  {"id": "c1", "start": 192.4, "end": 228.0, "hook": "Why nobody buys your product", "title": "pricing mistake"},
  {"id": "c2", "start": 611.0, "end": 650.5, "hook": "Ebook → course in 1 step"}
]}
```
Start slightly before the first word and end slightly after the last (the transcript times are exact; the script pads by a tenth of a second).

YouTube edit mode: one clip from the first useful sentence to the end, `"hook"` empty or a short title, and `"format": "16:9"` in `style.json`.

## 4. Check, then render

Preview first (fast, three stills per clip side by side, captions burned in):
```bash
python3 scripts/make_clips.py <project> --preview          # all clips
python3 scripts/make_clips.py <project> --preview --only c2
```
Open every `clips/<id>_preview.jpg` and look before showing the user: is the face inside the frame and not cut at the edge, is the caption readable and clear of the face, does the hook fit in its box? Fix `style.json` (position, size, words, layout) and preview again. If face framing jumps or misses, switch that video to `blur` or `center`.

Then render:
```bash
python3 scripts/make_clips.py <project>                    # or --only c1,c3
```
Each clip prints its final length and how many pieces it was cut into. Check every MP4 by pulling a few frames (`ffmpeg -ss 5 -i clips/c1.mp4 -frames:v 1 check.jpg`) before you say it's done.

## 5. Deliver

For every clip give the user:
- the file `clips/<id>.mp4` (1080×1920, 30 fps, H.264 + AAC, ready to upload) and `clips/<id>.srt` (for platforms that take a separate subtitle file; the MP4 already has captions burned in),
- a **post caption** for Instagram/TikTok: one strong first line (the hook in other words), 1–2 short lines of value, a call to action (comment a word, follow for part 2, save it), 3–5 relevant hashtags, in the video's language,
- a **YouTube Shorts title** under 60 characters.

Mention what you cut ("12 pauses and 3 fillers removed, 41 s → 34 s") so they know the edit was real.

## Troubleshooting

- "No ffmpeg with libass found": `pip install imageio-ffmpeg` in the same environment (see Setup).
- `I` instead of `İ` in Turkish upper-case captions: the language is unknown (an imported `.srt`). Transcribe with `--language tr` or put `"language": "tr"` in `style.json`.
- "face tracking needs OpenCV 4": `pip install "opencv-python-headless<5"`.
- "no face found": the speaker is small, side-on, or not on screen. The script shows the whole frame on a blurred background for that clip; set `center` if you prefer a crop.
- Framing lags behind when the footage itself jumps between cameras or people: face following is made for one person on one camera. Use `blur`.
- Words cut off mid-syllable: raise `max_pause` (0.5) or turn `cut_pauses` off for that clip.
- Captions in the wrong language or with odd words: run again with `--language` set and a larger `--model`, or fix the word in `transcript.json` and render again (no need to transcribe again).
- Font not used: the family name in `style.json` must match the font's real family name exactly.
