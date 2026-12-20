#!/usr/bin/env python3
"""Turn an explainer/stickman project into a HyperFrames project and (optionally) render it.

  python3 to_hyperframes.py <project> [--format 16:9|9:16] [--render] [--fps 30] [--quality looks]

Writes <project>/hyperframes_<format>/ (index.html, package.json, hyperframes.json and the assets).
Then, with --render, runs `npx hyperframes render` and writes <project>/video_<format>_hf.mp4.
Open the folder with `npx hyperframes preview` to see it in the HyperFrames studio.

Needs Node.js 22+ and ffmpeg. HyperFrames is Apache-2.0 (free, also commercially).
The scene page itself is unchanged: a GSAP timeline drives the page's own window.__seek(t).
"""
import argparse, json, os, re, shutil, subprocess, sys

HF_VERSION = "0.10.46"   # tested version; change to "latest" at your own risk
SKIP = {".DS_Store"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--format", choices=["16:9", "9:16"], default="16:9")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--quality", default="looks", help="draft | looks | delivery")
    a = ap.parse_args()

    proj = os.path.abspath(a.project)
    tl = json.load(open(os.path.join(proj, "timeline.json"), encoding="utf-8"))
    total = tl["total"]
    W, H = (1920, 1080) if a.format == "16:9" else (1080, 1920)
    tag = a.format.replace(":", "x")
    out = os.path.join(proj, f"hyperframes_{tag}")
    os.makedirs(out, exist_ok=True)

    # copy assets (everything except renders, stills and other HyperFrames folders)
    for name in os.listdir(proj):
        src = os.path.join(proj, name)
        if name in SKIP or name.startswith("hyperframes_") or name in ("stills", "index.html"):
            continue
        if name.endswith((".mp4", ".mov", ".webm")):
            continue
        dst = os.path.join(out, name)
        if os.path.isdir(src):
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)

    html = open(os.path.join(proj, "index.html"), encoding="utf-8").read()
    portrait = "true" if a.format == "9:16" else "false"
    head_inject = (
        '<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>\n'
        f'<script>window.__RENDER__=true;window.__PORTRAIT__={portrait};</script>\n'
        f'<style>:root{{--W:{W}px;--H:{H}px}}</style>\n'
        f'<meta name="viewport" content="width={W}, height={H}">\n')
    html = html.replace("<head>", "<head>\n" + head_inject, 1)
    # the template's own <audio id="vo"> is for live preview only; HyperFrames gets a clip track instead
    html = re.sub(r'<audio id="vo"[^>]*></audio>', "", html)
    m = re.search(r"<body[^>]*>", html)
    if not m:
        sys.exit("index.html has no <body> tag")
    root_open = (f'\n<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" '
                 f'data-width="{W}" data-height="{H}" data-fps="{a.fps}">\n')
    audio = ""
    if os.path.exists(os.path.join(proj, "narration.wav")):
        audio = (f'<audio id="narration" class="clip" src="narration.wav" data-start="0" '
                 f'data-duration="{total}" data-track-index="1" data-volume="1"></audio>\n')
    driver = f"""
<script>
(function(){{
  // HyperFrames seeks this GSAP timeline; the proxy setter hands every time to the page's own seek().
  var cur = 0, p = {{}};
  Object.defineProperty(p, "t", {{ get: function(){{ return cur; }}, set: function(v){{ cur = v; if (window.__seek) window.__seek(v); }} }});
  var tl = gsap.timeline({{ paused: true }});
  tl.fromTo(p, {{ t: 0 }}, {{ t: {total}, duration: {total}, ease: "none", immediateRender: false }}, 0);
  window.__timelines = window.__timelines || {{}};
  window.__timelines["main"] = tl;
  tl.seek(0);
}})();
</script>
"""
    body_end = html.rfind("</body>")
    html = html[:m.end()] + root_open + html[m.end():body_end] + audio + "</div>\n" + driver + html[body_end:]
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(html)

    json.dump({"name": os.path.basename(proj) + "-" + tag, "private": True, "type": "module",
               "scripts": {k: f"npx --yes hyperframes@{HF_VERSION} {k if k != 'dev' else 'preview'}"
                           for k in ("dev", "check", "render")}},
              open(os.path.join(out, "package.json"), "w"), indent=2)
    json.dump({"paths": {"assets": "."}, "media": {"autoProxy": True}},
              open(os.path.join(out, "hyperframes.json"), "w"), indent=2)
    print("HyperFrames project:", out)

    if a.render:
        video = os.path.join(proj, f"video_{tag}_hf.mp4")
        env = dict(os.environ, HYPERFRAMES_SKIP_SKILLS="1")
        subprocess.run(["npx", "--yes", f"hyperframes@{HF_VERSION}", "render", "-o", video,
                        "--fps", str(a.fps), "--quality", a.quality], cwd=out, check=True, env=env)
        print("done:", video)
    else:
        print(f"preview: cd '{out}' && npx hyperframes@{HF_VERSION} preview")
        print(f"render:  cd '{out}' && npx hyperframes@{HF_VERSION} render -o ../video_{tag}_hf.mp4")


if __name__ == "__main__":
    main()
