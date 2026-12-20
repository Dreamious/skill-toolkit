#!/usr/bin/env python3
"""Word-level transcript of a long video, for picking short clips.

  python3 transcribe.py <video> <project> [--model small] [--language tr]
  python3 transcribe.py <video> <project> --srt existing.srt     # reuse subtitles you already have

Writes:
  <project>/transcript.json  {"source", "duration", "language", "words":[{"w","start","end"}], "segments":[{"start","end","text"}]}
  <project>/transcript.txt   one line per sentence: "[mm:ss.s - mm:ss.s] text"  (this is what Claude reads)

Transcription runs locally with faster-whisper (free; the model downloads once, ~500 MB for "small").
Models: tiny, base, small (default, good balance), medium, large-v3 (best, slow on CPU).
"""
import argparse, json, os, re, subprocess


def duration(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                 "-of", "default=nw=1:nk=1", path], capture_output=True, text=True, check=True).stdout)


def ts(t):
    m, s = divmod(t, 60)
    return f"{int(m):02}:{s:04.1f}"


def from_srt(path):
    def sec(x):
        h, m, s = x.replace(",", ".").split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    words, segs = [], []
    blocks = re.split(r"\n\s*\n", open(path, encoding="utf-8-sig").read().strip())
    for b in blocks:
        lines = b.strip().splitlines()
        tl = next((l for l in lines if "-->" in l), None)
        if not tl:
            continue
        a, z = [sec(x.strip().split()[0]) for x in tl.split("-->")]
        text = " ".join(l for l in lines[lines.index(tl) + 1:]).strip()
        text = re.sub(r"<[^>]+>", "", text)
        toks = text.split()
        if not toks:
            continue
        segs.append({"start": round(a, 3), "end": round(z, 3), "text": text})
        weights = [len(t) + 2 for t in toks]; tot = sum(weights); t = a
        for tok, k in zip(toks, weights):          # SRT has no word timing: spread by word length
            d = (z - a) * k / tot
            words.append({"w": tok, "start": round(t, 3), "end": round(t + d, 3)}); t += d
    return words, segs


def from_whisper(video, model, language):
    from faster_whisper import WhisperModel
    m = WhisperModel(model, device="auto", compute_type="int8")
    seg_iter, info = m.transcribe(video, language=language, word_timestamps=True, vad_filter=True)
    words, segs = [], []
    for s in seg_iter:
        segs.append({"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip()})
        for w in (s.words or []):
            if w.word.strip():
                words.append({"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)})
        print(f"\r{ts(s.end)} transcribed", end="", flush=True)
    print(f"\nlanguage: {info.language}")
    return words, segs, info.language


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("project")
    ap.add_argument("--model", default="small")
    ap.add_argument("--language", default=None, help="e.g. tr, en; empty = auto-detect")
    ap.add_argument("--srt", default=None)
    a = ap.parse_args()
    os.makedirs(a.project, exist_ok=True)
    video = os.path.abspath(a.video)
    if a.srt:
        words, segs = from_srt(a.srt); lang = a.language
    else:
        words, segs, lang = from_whisper(video, a.model, a.language)
    json.dump({"source": video, "duration": duration(video), "language": lang, "words": words, "segments": segs},
              open(os.path.join(a.project, "transcript.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(os.path.join(a.project, "transcript.txt"), "w", encoding="utf-8") as f:
        for s in segs:
            f.write(f"[{ts(s['start'])} - {ts(s['end'])}] {s['text']}\n")
    print(f"{len(segs)} sentences, {len(words)} words -> {a.project}/transcript.txt")


if __name__ == "__main__":
    main()
