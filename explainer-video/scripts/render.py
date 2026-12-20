#!/usr/bin/env python3
"""Render <project>/index.html frame by frame into an MP4 with the narration.

  python3 render.py <project> [--format 16:9|9:16] [--fps 30] [--out video.mp4]
  python3 render.py <project> --stills          # one PNG per scene for a quick check

Needs: ffmpeg, and Playwright with Chromium
  pip install playwright && python3 -m playwright install chromium
Writes <project>/<out> and <project>/captions.srt.
"""
import argparse, json, os, subprocess, sys


def srt_time(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h):02}:{int(m):02}:{int(s):02},{int(round((s % 1) * 1000)):03}"


def write_srt(tl, path, per=7):
    groups = []
    for sc in tl["scenes"]:
        w = sc.get("words") or []
        groups += [w[i:i + per] for i in range(0, len(w), per)]
    lines = []
    for n, g in enumerate(groups, 1):
        end = g[-1]["end"] + 0.2
        if n < len(groups):
            end = min(end, groups[n][0]["start"])  # never overlap the next line
        lines += [str(n), f"{srt_time(g[0]['start'])} --> {srt_time(end)}", " ".join(x["word"] for x in g), ""]
    open(path, "w", encoding="utf-8").write("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--format", choices=["16:9", "9:16"], default="16:9")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--out", default=None)
    ap.add_argument("--stills", action="store_true", help="save the middle frame of each scene as PNG and stop")
    ap.add_argument("--chrome", default=os.environ.get("CHROME_PATH"), help="optional Chromium/Chrome executable")
    a = ap.parse_args()

    proj = os.path.abspath(a.project)
    tl = json.load(open(os.path.join(proj, "timeline.json"), encoding="utf-8"))
    W, H = (1920, 1080) if a.format == "16:9" else (1080, 1920)
    out = os.path.join(proj, a.out or f"video_{a.format.replace(':', 'x')}.mp4")
    total = tl["total"]
    frames = int(round(total * a.fps))

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        kw = {"args": ["--autoplay-policy=no-user-gesture-required", "--allow-file-access-from-files"]}
        if a.chrome:
            kw["executable_path"] = a.chrome
        try:
            browser = p.chromium.launch(**kw)
        except Exception:
            # Some agent sandboxes (Codex on a Mac) block Chromium's helper processes; one process works there.
            browser = p.chromium.launch(**{**kw, "args": kw["args"] + ["--single-process"]})
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        portrait = "true" if a.format == "9:16" else "false"
        page.add_init_script(f"window.__RENDER__=true;window.__PORTRAIT__={portrait};")
        page.add_init_script(
            "document.addEventListener('DOMContentLoaded',()=>{"
            f"document.documentElement.style.setProperty('--W','{W}px');"
            f"document.documentElement.style.setProperty('--H','{H}px');}});")
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("file://" + os.path.join(proj, "index.html"))
        page.wait_for_function("typeof window.__seek === 'function'")
        page.evaluate("document.fonts.ready")
        for e in errors:
            print("page:", e, file=sys.stderr)

        if a.stills:
            sd = os.path.join(proj, "stills"); os.makedirs(sd, exist_ok=True)
            for sc in tl["scenes"]:
                t = sc["start"] + min(sc["duration"] * 0.7, sc["duration"] - 0.05)
                page.evaluate(f"window.__seek({t})")
                page.screenshot(path=os.path.join(sd, f"{sc['id']}.png"))
            print("stills in", sd)
            browser.close()
            return

        audio = os.path.join(proj, "narration.wav")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(a.fps),
               "-c:v", "mjpeg", "-i", "-"]
        if os.path.exists(audio):
            cmd += ["-i", audio, "-c:a", "aac", "-b:a", "192k", "-shortest"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
                "-movflags", "+faststart", out]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(frames):
            page.evaluate(f"window.__seek({i / a.fps})")
            ff.stdin.write(page.screenshot(type="jpeg", quality=92))
            if i % (a.fps * 5) == 0:
                print(f"\rframe {i}/{frames}", end="", flush=True)
        ff.stdin.close(); ff.wait()
        browser.close()
    write_srt(tl, os.path.join(proj, "captions.srt"))
    print(f"\ndone: {out} ({total:.1f}s, {W}x{H})")


if __name__ == "__main__":
    main()
