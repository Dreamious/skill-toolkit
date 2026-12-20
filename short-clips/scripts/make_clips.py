#!/usr/bin/env python3
"""Cut vertical short clips (Reels / TikTok / Shorts) from a long video.

  python3 make_clips.py <project> [--only c1,c2] [--preview]

Reads <project>/transcript.json, <project>/clips.json and (optional) <project>/style.json.
For every clip: keeps only the spoken parts (drops pauses and filler words), reframes to 9:16
(following the speaker's face, or a blurred-background layout), adds punch-in zooms on the cuts,
word-highlighted captions and a hook title, and writes <project>/clips/<id>.mp4 + <id>.srt.
--preview writes <project>/clips/<id>_preview.jpg (3 frames) instead of the full video.

clips.json:
  {"clips": [{"id": "c1", "start": 754.2, "end": 801.9, "hook": "Nobody tells you this", "title": "..."}]}
style.json (every key optional, defaults below):
  {"layout": "face" | "center" | "blur", "cut_pauses": true, "max_pause": 0.35, "zoom": true,
   "caption": {"font": "Arial Black", "size": 78, "color": "#FFFFFF", "highlight": "#FFD84D",
               "outline": "#000000", "outline_w": 6, "y": 0.70, "words": 3, "upper": true, "box": false},
   "hook":    {"show": true, "seconds": 2.8, "font": "Arial Black", "size": 70, "color": "#111111",
               "bg": "#FFFFFF", "y": 0.16}}
Needs: ffmpeg (with libass; falls back to imageio-ffmpeg), numpy, and OpenCV 4:
  pip install "opencv-python-headless<5" numpy imageio-ffmpeg
"""
import argparse, json, os, re, subprocess, sys
import numpy as np

W, H, FPS = 1080, 1920, 30
FILLERS = {"um", "uh", "erm", "uhm", "hmm", "mm", "mmm", "ıı", "ııı", "ı", "ee", "eee", "e", "aa", "ah", "eh", "ehm"}
DEFAULT = {"format": "9:16", "layout": "face", "cut_pauses": True, "max_pause": 0.35, "zoom": True,
           "caption": {"font": "Arial Black", "size": 78, "color": "#FFFFFF", "highlight": "#FFD84D",
                       "outline": "#000000", "outline_w": 6, "y": 0.70, "words": 3, "upper": True, "box": False},
           "hook": {"show": True, "seconds": 2.8, "font": "Arial Black", "size": 70, "color": "#111111",
                    "bg": "#FFFFFF", "y": 0.16}}


def find_ffmpeg():
    """An ffmpeg with libass (captions). Homebrew's plain ffmpeg no longer has it, so fall back to
    ffmpeg-full or to the binary that `pip install imageio-ffmpeg` brings along."""
    found = [os.environ.get("FFMPEG"), "ffmpeg", "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg",
             "/usr/local/opt/ffmpeg-full/bin/ffmpeg"]
    try:
        import imageio_ffmpeg
        found.append(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        pass
    for f in filter(None, found):
        try:
            r = subprocess.run([f, "-hide_banner", "-filters"], capture_output=True, text=True)
        except OSError:
            continue
        if re.search(r"^\s*\S+\s+ass\s", r.stdout, re.M):
            return f
    sys.exit("No ffmpeg with libass found (needed for captions). Run: pip install imageio-ffmpeg")


FFMPEG = "ffmpeg"                                            # set in main()


def merge(a, b):
    out = dict(a)
    for k, v in (b or {}).items():
        out[k] = merge(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v
    return out


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    return s["width"], s["height"]


def upper(s, lang):
    """Upper case that respects Turkish/Azeri dotted and dotless i (izle -> İZLE, not IZLE)."""
    if (lang or "").lower()[:2] in ("tr", "az"):
        s = s.replace("i", "İ").replace("ı", "I")
    return s.upper()


def norm(w):
    return re.sub(r"[^\wçğıöşü]", "", w.lower())


# ---------- 1. which parts of the clip to keep ----------
def keep_segments(words, start, end, cut_pauses, max_pause):
    ws = [w for w in words if w["start"] >= start - 0.05 and w["end"] <= end + 0.05]
    if not cut_pauses:
        return [(start, end)], ws
    ws = [w for w in ws if norm(w["w"]) not in FILLERS]
    segs = []
    for w in ws:
        a, b = max(start, w["start"] - 0.08), min(end, w["end"] + 0.10)
        if segs and a - segs[-1][1] <= max_pause:
            segs[-1][1] = max(segs[-1][1], b)
        else:
            segs.append([a, b])
    return [(a, b) for a, b in segs if b - a > 0.15], ws


def remap(words, segs):
    """Source times -> times in the cut clip."""
    out, offset = [], 0.0
    for a, b in segs:
        for w in words:
            if w["start"] >= a - 0.01 and w["end"] <= b + 0.01:
                out.append({"w": w["w"], "start": w["start"] - a + offset, "end": w["end"] - a + offset})
        offset += b - a
    return out, offset


def cut(src, segs, out):
    parts, fc = [], []
    for i, (a, b) in enumerate(segs):
        fc.append(f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS,fps={FPS}[v{i}];"
                  f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.02,afade=t=out:st={max(0,b-a-0.03):.3f}:d=0.03[a{i}]")
        parts.append(f"[v{i}][a{i}]")
    fc.append("".join(parts) + f"concat=n={len(segs)}:v=1:a=1[v][a]")
    graph = ";\n".join(fc)
    script = out + ".filter.txt"
    with open(script, "w") as f:
        f.write(graph)
    # A long graph does not fit on a command line. ffmpeg 7+ reads it with -/filter_complex;
    # older versions only know -filter_complex_script (removed in newer ones).
    ways = [["-filter_complex", graph]] if len(graph) < 20000 else \
           [["-/filter_complex", script], ["-filter_complex_script", script]]
    try:
        for way in ways:
            r = subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", src, *way,
                                "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "16", "-preset", "veryfast",
                                "-c:a", "aac", "-b:a", "192k", out], capture_output=True, text=True)
            if r.returncode == 0:
                return
        sys.exit("ffmpeg could not cut the clip:\n" + r.stderr[-2000:])
    finally:
        os.remove(script)


# ---------- 2. reframe to 9:16 ----------
class Framer:
    def __init__(self, sw, sh, layout, video=None):
        import cv2
        self.cv2, self.sw, self.sh = cv2, sw, sh
        self.cw = int(round(sh * 9 / 16))                    # crop width in source pixels
        if W > H:                                            # 16:9 output (YouTube edit): keep the whole frame
            layout = "full"
        elif self.cw >= sw:                                  # source already narrow: nothing to crop
            layout = "blur"
        self.layout = layout
        self.path = None
        if self.layout == "face":
            if hasattr(cv2, "CascadeClassifier"):            # OpenCV 4.x; 5.x dropped Haar cascades
                self.path = self.scan(video)
            else:
                print('face tracking needs OpenCV 4: pip install "opencv-python-headless<5" (using centre crop)')

    def scan(self, video, rate=3):
        """First pass: find the speaker's face 3x a second, then smooth into a calm camera path."""
        cv2 = self.cv2
        det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        sw2 = 480; sh2 = int(self.sh * sw2 / self.sw) // 2 * 2
        r = subprocess.Popen([FFMPEG, "-loglevel", "error", "-i", video, "-vf", f"fps={rate},scale={sw2}:{sh2}",
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
        xs = []
        minf = int(sh2 * 0.10)                               # ignore tiny "faces" (posters, noise)
        while True:
            b = r.stdout.read(sw2 * sh2)
            if len(b) < sw2 * sh2:
                break
            g = np.frombuffer(b, np.uint8).reshape(sh2, sw2)
            f = det.detectMultiScale(g, 1.12, 6, minSize=(minf, minf))
            xs.append((max(f, key=lambda q: q[2] * q[3])[0] + max(f, key=lambda q: q[2] * q[3])[2] / 2) * self.sw / sw2 if len(f) else None)
        r.wait()
        if not any(x is not None for x in xs):
            print("no face found: showing the whole frame on a blurred background")
            self.layout = "blur"                              # a centre crop would cut screens and slides in half
            return None
        last = next(x for x in xs if x is not None)           # fill gaps with the nearest known position
        for i, x in enumerate(xs):
            if x is None: xs[i] = last
            else: last = x
        k = rate * 2                                          # 2-second median: ignores one-off misdetections
        med = [float(np.median(xs[max(0, i - k):i + k + 1])) for i in range(len(xs))]
        cam, out = med[0], []
        for m in med:                                         # hold still until the subject really moves
            if abs(m - cam) > 0.07 * self.sw:
                cam = m
            out.append(cam)
        sm, acc = [], out[0]
        for v in out:                                         # ease between holds
            acc += (v - acc) * 0.35; sm.append(acc)
        return np.array(sm), rate

    def crop_x(self, t):
        if not self.path:
            return (self.sw - self.cw) // 2
        arr, rate = self.path
        i = min(len(arr) - 1, t * rate); i0 = int(i); i1 = min(len(arr) - 1, i0 + 1)
        cx = arr[i0] + (arr[i1] - arr[i0]) * (i - i0)
        return int(min(max(cx - self.cw / 2, 0), self.sw - self.cw))

    def frame(self, img, zoom, t):
        cv2 = self.cv2
        if self.layout in ("face", "center"):
            x = self.crop_x(t)
            crop = img[:, x:x + self.cw]
            if zoom > 1.001:
                ch, cw = int(self.sh / zoom), int(self.cw / zoom)
                y0, x0 = int((self.sh - ch) * 0.35), (self.cw - cw) // 2   # zoom slightly above centre (faces)
                crop = crop[y0:y0 + ch, x0:x0 + cw]
            return cv2.resize(crop, (W, H), interpolation=cv2.INTER_LINEAR)
        if self.layout == "full":
            if zoom > 1.001:
                ch, cw = int(self.sh / zoom), int(self.sw / zoom)
                y0, x0 = int((self.sh - ch) * 0.35), (self.sw - cw) // 2
                img = img[y0:y0 + ch, x0:x0 + cw]
            if abs(img.shape[1] / img.shape[0] - W / H) < 0.01:
                return cv2.resize(img, (W, H), interpolation=cv2.INTER_LINEAR)
            fit = min(W / img.shape[1], H / img.shape[0])     # other shapes: fit inside, dark bars
            fw, fh = int(img.shape[1] * fit) // 2 * 2, int(img.shape[0] * fit) // 2 * 2
            out = np.zeros((H, W, 3), np.uint8)
            out[(H - fh) // 2:(H - fh) // 2 + fh, (W - fw) // 2:(W - fw) // 2 + fw] = cv2.resize(img, (fw, fh))
            return out
        # blur: whole frame across the width, blurred copy behind it
        small = cv2.resize(img, (W // 8, H // 8))
        bg = cv2.resize(cv2.GaussianBlur(small, (0, 0), 6), (W, H))
        bg = (bg * 0.55).astype(np.uint8)
        fw = int(W * zoom); fh = int(self.sh * fw / self.sw)
        fg = cv2.resize(img, (fw, fh))
        y0 = (H - fh) // 2 - (int(H * 0.04) if fh < H * 0.9 else 0)   # already vertical: fill the frame, no shift
        x0 = (W - fw) // 2
        ys, ye = max(0, y0), min(H, y0 + fh); xs, xe = max(0, x0), min(W, x0 + fw)
        bg[ys:ye, xs:xe] = fg[ys - y0:ye - y0, xs - x0:xe - x0]
        return bg


# ---------- 3. captions + hook as ASS ----------
def ass_color(hexc, alpha=0):
    h = hexc.lstrip("#")
    return f"&H{alpha:02X}{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def ass_time(t):
    h, r = divmod(max(t, 0), 3600); m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02}:{s:05.2f}"


def build_ass(words, total, st, hook_text, lang=None):
    c, hk = st["caption"], st["hook"]
    box = 3 if c.get("box") else 1
    lines = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "",
             "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
             f"Style: Cap,{c['font']},{c['size']},{ass_color(c['color'])},{ass_color(c['highlight'])},{ass_color(c['outline'])},"
             f"{ass_color('#000000', 0x60)},-1,0,0,0,100,100,0,0,{box},{c['outline_w']},0,5,60,60,0,1",
             f"Style: Hook,{hk['font']},{hk['size']},{ass_color(hk['color'])},{ass_color(hk['color'])},{ass_color(hk['bg'])},"
             f"{ass_color(hk['bg'])},-1,0,0,0,100,100,0,0,3,18,0,5,80,80,0,1",
             "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    y = int(H * c["y"]); n = max(1, int(c["words"]))
    hi = ass_color(c["highlight"])
    groups = [words[i:i + n] for i in range(0, len(words), n)]
    for gi, g in enumerate(groups):
        g_end = groups[gi + 1][0]["start"] if gi + 1 < len(groups) else g[-1]["end"] + 0.4
        for wi, w in enumerate(g):
            a = w["start"] if wi else g[0]["start"]
            z = g[wi + 1]["start"] if wi + 1 < len(g) else g_end
            if z - a < 0.02:
                continue
            txt = []
            for k, x in enumerate(g):
                word = upper(x["w"], lang) if c.get("upper") else x["w"]
                word = word.replace("{", "(").replace("}", ")")
                txt.append(f"{{\\c{hi}\\fscx108\\fscy108}}{word}{{\\r}}" if k == wi else word)
            pop = "\\fscx92\\fscy92\\t(0,90,\\fscx100\\fscy100)" if wi == 0 else ""
            lines.append(f"Dialogue: 0,{ass_time(a)},{ass_time(z)},Cap,,0,0,0,,{{\\pos({W//2},{y}){pop}}}{' '.join(txt)}")
    if hook_text and hk.get("show", True):
        t = upper(hook_text, lang) if c.get("upper") else hook_text
        lines.append(f"Dialogue: 1,{ass_time(0)},{ass_time(min(hk['seconds'], total))},Hook,,0,0,0,,"
                     f"{{\\pos({W//2},{int(H*hk['y'])})\\fad(120,200)\\q0}}{t}")
    return "\n".join(lines) + "\n"


def write_srt(words, path, per=6):
    def tt(t):
        h, r = divmod(t, 3600); m, s = divmod(r, 60)
        return f"{int(h):02}:{int(m):02}:{int(s):02},{int(round((s % 1) * 1000)) % 1000:03}"
    g = [words[i:i + per] for i in range(0, len(words), per)]
    with open(path, "w", encoding="utf-8") as f:
        for i, x in enumerate(g, 1):
            end = min(x[-1]["end"] + 0.2, g[i][0]["start"]) if i < len(g) else x[-1]["end"] + 0.2
            f.write(f"{i}\n{tt(x[0]['start'])} --> {tt(end)}\n{' '.join(w['w'] for w in x)}\n\n")


def fontsdir(proj):
    """Own fonts: drop .ttf/.otf files into <project>/fonts and name the family in style.json."""
    d = os.path.join(proj, "fonts")
    if not os.path.isdir(d):
        return ""
    return ":fontsdir='" + d.replace("\\", "/").replace(":", "\\:").replace("'", "\\'") + "'"


# ---------- 4. one clip ----------
def make_clip(proj, src, words_all, clip, st, preview, lang=None):
    cid = clip["id"]
    outdir = os.path.join(proj, "clips"); os.makedirs(outdir, exist_ok=True)
    segs, ws = keep_segments(words_all, clip["start"], clip["end"], st["cut_pauses"], st["max_pause"])
    if not segs:
        print(f"{cid}: no speech in range, skipped"); return
    words, total = remap(ws, segs)
    tmp = os.path.join(outdir, f".{cid}_cut.mp4")
    cut(src, segs, tmp)
    sw, sh = probe(tmp)
    fr = Framer(sw, sh, st["layout"], tmp)
    # zoom: alternate 1.0 / 1.10 at every cut so jump cuts feel intentional
    bounds, acc = [], 0.0
    for a, b in segs:
        bounds.append(acc); acc += b - a
    def zoom_at(t):
        if not st["zoom"]:
            return 1.0
        i = max(k for k, s in enumerate(bounds) if s <= t + 1e-6)
        return 1.10 if i % 2 else 1.0
    ass = os.path.join(outdir, f"{cid}.ass")
    open(ass, "w", encoding="utf-8").write(build_ass(words, total, st, clip.get("hook"), lang))
    reader = subprocess.Popen([FFMPEG, "-loglevel", "error", "-i", tmp, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                              stdout=subprocess.PIPE)
    fsize = sw * sh * 3
    out = os.path.join(outdir, f"{cid}.mp4")
    if preview:
        import cv2
        picks = {int(total * FPS * p) for p in (0.08, 0.45, 0.8)}; shots = []
    else:
        ass_esc = ass.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        writer = subprocess.Popen([FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                                   "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", tmp,
                                   "-map", "0:v", "-map", "1:a", "-vf", f"ass='{ass_esc}'" + fontsdir(proj),
                                   "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                                   "-c:a", "copy", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    i = 0
    while True:
        buf = reader.stdout.read(fsize)
        if len(buf) < fsize:
            break
        img = np.frombuffer(buf, np.uint8).reshape(sh, sw, 3)
        frame = fr.frame(img, zoom_at(i / FPS), i / FPS)
        if preview:
            if i in picks:
                p = os.path.join(outdir, f".{cid}_{i}.png"); cv2.imwrite(p, frame); shots.append((i, p))
        else:
            writer.stdin.write(frame.tobytes())
        i += 1
    reader.wait()
    if preview:
        # burn captions onto the stills too, then join them side by side
        outs = []
        for k, p in shots:
            q = p.replace(".png", "_c.png")
            ass_esc = ass.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", p, "-vf",
                            f"setpts=PTS+{k/FPS}/TB,ass='{ass_esc}'" + fontsdir(proj), "-frames:v", "1", q], check=True)
            outs.append(q)
        prev = os.path.join(outdir, f"{cid}_preview.jpg")
        args = sum([["-i", q] for q in outs], [])
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", *args, "-filter_complex",
                        f"hstack=inputs={len(outs)},scale=1620:-1", prev], check=True)
        for _, p in shots: os.remove(p)
        for q in outs: os.remove(q)
        print(f"{cid}: preview {prev} (layout {fr.layout}, {total:.1f}s after cuts, {len(segs)} pieces)")
    else:
        writer.stdin.close(); writer.wait()
        write_srt(words, os.path.join(outdir, f"{cid}.srt"))
        print(f"{cid}: {out} ({total:.1f}s from {clip['end']-clip['start']:.1f}s, {len(segs)} pieces, layout {fr.layout})")
    os.remove(tmp)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--only", default="")
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    proj = os.path.abspath(a.project)
    tr = json.load(open(os.path.join(proj, "transcript.json"), encoding="utf-8"))
    clips = json.load(open(os.path.join(proj, "clips.json"), encoding="utf-8"))["clips"]
    sp = os.path.join(proj, "style.json")
    st = merge(DEFAULT, json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {})
    user_st = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    if "font" in user_st.get("caption", {}) and "font" not in user_st.get("hook", {}):
        st["hook"]["font"] = st["caption"]["font"]           # one font choice covers both
    global W, H, FFMPEG
    FFMPEG = find_ffmpeg()
    if st["format"] == "16:9":
        W, H = 1920, 1080
        # captions sized for a wide frame unless the style says otherwise
        user = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
        uc, uh = user.get("caption", {}), user.get("hook", {})
        if "size" not in uc: st["caption"]["size"] = 64
        if "y" not in uc: st["caption"]["y"] = 0.84
        if "words" not in uc: st["caption"]["words"] = 5
        if "size" not in uh: st["hook"]["size"] = 58
        if "y" not in uh: st["hook"]["y"] = 0.12
    only = set(filter(None, a.only.split(",")))
    for c in clips:
        if not only or c["id"] in only:
            make_clip(proj, tr["source"], tr["words"], c, st, a.preview, st.get("language") or tr.get("language"))


if __name__ == "__main__":
    main()
