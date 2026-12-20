#!/usr/bin/env python3
"""Narration for an explainer project.

Reads <project>/script.json:
  {"voice": "tr-TR-EmelNeural", "rate": "+0%", "pitch": "+0Hz", "gap": 0.35,
   "scenes": [{"id": "s01", "text": "..."}, ...]}

Writes:
  <project>/audio/<id>.mp3 (or .aiff/.wav)  one file per scene
  <project>/narration.wav                   all scenes joined, with gaps
  <project>/timeline.json                   scene start/duration + word timings

Engines (--engine):
  edge  free Microsoft neural voices through the edge-tts package (default, needs internet)
  say   macOS built-in voices, offline (voice name like "Yelda" or "Samantha")
  none  silent placeholder, timed from word count (for layout tests)
"""
import argparse, asyncio, json, os, re, shutil, subprocess, sys

WPS = 2.6  # words per second, used to time silent placeholders and fallback captions


def ffprobe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path],
        capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def even_words(text, duration):
    """Spread words over the clip in proportion to their length (fallback timing)."""
    words = text.split()
    if not words:
        return []
    weights = [len(w) + 2 for w in words]
    total = sum(weights)
    t, out = 0.0, []
    for w, k in zip(words, weights):
        d = duration * k / total
        out.append({"word": w, "start": round(t, 3), "end": round(t + d, 3)})
        t += d
    return out


async def edge_scene(text, voice, rate, pitch, mp3_path):
    import edge_tts
    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    words = []
    with open(mp3_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                s = chunk["offset"] / 1e7
                words.append({"word": chunk["text"], "start": round(s, 3),
                              "end": round(s + chunk["duration"] / 1e7, 3)})
    return words


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--engine", choices=["edge", "say", "none"], default="edge")
    a = ap.parse_args()

    proj = os.path.abspath(a.project)
    cfg = json.load(open(os.path.join(proj, "script.json"), encoding="utf-8"))
    voice = cfg.get("voice", "en-US-AndrewMultilingualNeural")
    rate = cfg.get("rate", "+0%")
    pitch = cfg.get("pitch", "+0Hz")   # e.g. "-5Hz" deeper, "+5Hz" brighter
    gap = float(cfg.get("gap", 0.35))
    adir = os.path.join(proj, "audio")
    os.makedirs(adir, exist_ok=True)

    scenes, t = [], 0.0
    wavs = []
    for sc in cfg["scenes"]:
        sid, text = sc["id"], sc["text"].strip()
        wav = os.path.join(adir, f"{sid}.wav")
        words = None
        if a.engine == "edge":
            mp3 = os.path.join(adir, f"{sid}.mp3")
            words = asyncio.run(edge_scene(text, voice, rate, pitch, mp3))
            src = mp3
        elif a.engine == "say":
            if not shutil.which("say"):
                sys.exit("The 'say' engine only works on macOS.")
            src = os.path.join(adir, f"{sid}.aiff")
            subprocess.run(["say", "-v", voice, "-o", src, text], check=True)
        else:
            dur = max(1.5, len(text.split()) / WPS)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                            "anullsrc=r=48000:cl=stereo", "-t", f"{dur:.3f}", wav], check=True)
            src = wav
        if src != wav:
            # normalise every scene to the same wav format, then pad the gap after it
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src,
                            "-ar", "48000", "-ac", "2", wav], check=True)
        dur = ffprobe_duration(wav)
        if not words:
            words = even_words(text, dur)
        scenes.append({"id": sid, "text": text, "start": round(t, 3),
                       "duration": round(dur + gap, 3), "speech": round(dur, 3),
                       "words": [{**w, "start": round(w["start"] + t, 3), "end": round(w["end"] + t, 3)} for w in words]})
        wavs.append((wav, gap))
        t += dur + gap

    # join scenes with gaps into one narration track
    inputs, filt = [], []
    for i, (w, g) in enumerate(wavs):
        inputs += ["-i", w]
        filt.append(f"[{i}:a]apad=pad_dur={g}[a{i}]")
    filt.append("".join(f"[a{i}]" for i in range(len(wavs))) + f"concat=n={len(wavs)}:v=0:a=1[out]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filt),
                    "-map", "[out]", os.path.join(proj, "narration.wav")], check=True)

    tl = {"total": round(t, 3), "scenes": scenes}
    json.dump(tl, open(os.path.join(proj, "timeline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # same data as a script, so index.html can be previewed straight from disk (file://)
    with open(os.path.join(proj, "timeline.js"), "w", encoding="utf-8") as f:
        f.write("window.TIMELINE = " + json.dumps(tl, ensure_ascii=False) + ";\n")
    print(f"timeline.json written: {len(scenes)} scenes, {t:.1f}s")
    for s in scenes:
        print(f"  {s['id']}: start {s['start']:.2f}s, {s['duration']:.2f}s")


if __name__ == "__main__":
    main()
