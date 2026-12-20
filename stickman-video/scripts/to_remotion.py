#!/usr/bin/env python3
"""Turn an explainer/stickman project into a Remotion project and (optionally) render it.

  python3 to_remotion.py <project> [--format 16:9|9:16] [--render] [--fps 30]

Writes <project>/remotion_<format>/ : a small Remotion app whose only scene is the project's
index.html in an <IFrame>, seeked to every frame, with the narration as an <Audio> track.
With --render it installs packages (npm) and writes <project>/video_<format>_remotion.mp4.
Open it with `npm run studio` to scrub and preview in Remotion Studio.

Needs Node.js 18+ and npm. LICENSE: Remotion is free for individuals, companies of up to
3 people and non-profits; larger companies need a paid licence (remotion.dev/license).
"""
import argparse, json, os, re, shutil, subprocess

REMOTION_VERSION = "4.0.550"   # tested version
SKIP = {".DS_Store"}

ROOT_JSX = """import {Composition} from 'remotion';
import {Scene} from './Scene';

export const RemotionRoot = () => (
  <Composition id="Main" component={Scene}
    durationInFrames={%(frames)d} fps={%(fps)d} width={%(w)d} height={%(h)d} />
);
"""

SCENE_JSX = """import {useEffect, useRef, useState} from 'react';
import {AbsoluteFill, Audio, IFrame, continueRender, delayRender, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';

// The scenes live in public/scene/index.html (the same page the built-in renderer uses).
// Every frame we call the page's own window.__seek(seconds) and wait one paint before capture.
export const Scene = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const ref = useRef(null);
  const [ready, setReady] = useState(false);
  const [loadHandle] = useState(() => delayRender('scene page'));

  useEffect(() => {
    if (!ready) return;
    const win = ref.current && ref.current.contentWindow;
    if (!win || typeof win.__seek !== 'function') return;
    const h = delayRender('seek ' + frame);
    win.__seek(frame / fps);
    win.requestAnimationFrame(() => win.requestAnimationFrame(() => continueRender(h)));
  }, [frame, fps, ready]);

  return (
    <AbsoluteFill>
      <IFrame ref={ref} src={staticFile('scene/index.html')}
        style={{width: '100%%', height: '100%%', border: 0}}
        onLoad={() => {
          const win = ref.current.contentWindow;
          const wait = () => (typeof win.__seek === 'function'
            ? win.document.fonts.ready.then(() => { setReady(true); continueRender(loadHandle); })
            : setTimeout(wait, 20));
          wait();
        }} />
      %(audio)s
    </AbsoluteFill>
  );
};
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--format", choices=["16:9", "9:16"], default="16:9")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--fps", type=int, default=30)
    a = ap.parse_args()

    proj = os.path.abspath(a.project)
    tl = json.load(open(os.path.join(proj, "timeline.json"), encoding="utf-8"))
    W, H = (1920, 1080) if a.format == "16:9" else (1080, 1920)
    tag = a.format.replace(":", "x")
    out = os.path.join(proj, f"remotion_{tag}")
    scene = os.path.join(out, "public", "scene")
    os.makedirs(scene, exist_ok=True)
    os.makedirs(os.path.join(out, "src"), exist_ok=True)

    for name in os.listdir(proj):
        src = os.path.join(proj, name)
        if name in SKIP or name.startswith(("remotion_", "hyperframes_")) or name in ("stills", "index.html", "node_modules"):
            continue
        if name.endswith((".mp4", ".mov", ".webm")):
            continue
        dst = os.path.join(scene, name)
        if os.path.isdir(src):
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)

    html = open(os.path.join(proj, "index.html"), encoding="utf-8").read()
    portrait = "true" if a.format == "9:16" else "false"
    html = html.replace("<head>", "<head>\n"
                        f"<script>window.__RENDER__=true;window.__PORTRAIT__={portrait};</script>\n"
                        f"<style>:root{{--W:{W}px;--H:{H}px}}</style>\n", 1)
    html = re.sub(r'<audio id="vo"[^>]*></audio>', "", html)
    open(os.path.join(scene, "index.html"), "w", encoding="utf-8").write(html)

    frames = max(1, int(round(tl["total"] * a.fps)))
    audio = ("<Audio src={staticFile('scene/narration.wav')} />"
             if os.path.exists(os.path.join(proj, "narration.wav")) else "")
    open(os.path.join(out, "src", "Root.jsx"), "w").write(ROOT_JSX % {"frames": frames, "fps": a.fps, "w": W, "h": H})
    open(os.path.join(out, "src", "Scene.jsx"), "w").write(SCENE_JSX % {"audio": audio})
    open(os.path.join(out, "src", "index.js"), "w").write(
        "import {registerRoot} from 'remotion';\nimport {RemotionRoot} from './Root';\nregisterRoot(RemotionRoot);\n")
    video = f"../video_{tag}_remotion.mp4"
    json.dump({"name": (os.path.basename(proj) + "-remotion-" + tag).lower(), "private": True,
               "scripts": {"studio": "remotion studio src/index.js",
                           "render": f"remotion render src/index.js Main {video}"},
               "dependencies": {"remotion": REMOTION_VERSION, "@remotion/cli": REMOTION_VERSION,
                                "react": "^19.0.0", "react-dom": "^19.0.0"}},
              open(os.path.join(out, "package.json"), "w"), indent=2)
    print("Remotion project:", out)

    if a.render:
        if not os.path.isdir(os.path.join(out, "node_modules")):
            subprocess.run(["npm", "install", "--no-audit", "--no-fund"], cwd=out, check=True)
        cmd = ["npx", "remotion", "render", "src/index.js", "Main", video]
        if os.environ.get("CHROME_PATH"):
            cmd += ["--browser-executable", os.environ["CHROME_PATH"]]
        subprocess.run(cmd, cwd=out, check=True)
        print("done:", os.path.normpath(os.path.join(out, video)))
    else:
        print(f"preview: cd '{out}' && npm install && npm run studio")
        print(f"render:  cd '{out}' && npm run render")


if __name__ == "__main__":
    main()
