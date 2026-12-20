# Skill Toolkit

Three skills for Claude Code and Codex that make finished videos on your own computer. No video credits and no API keys.

| Skill | What it makes | Try saying |
|---|---|---|
| [explainer-video](explainer-video/SKILL.md) | Narrated, faceless explainer videos, animated with code | "Make a 45 second explainer about why the sky is blue" |
| [stickman-video](stickman-video/SKILL.md) | Narrated stick figure animations | "Make a stickman video about procrastination" |
| [short-clips](short-clips/SKILL.md) | Vertical clips from a long talking video, with captions | "Make 3 Reels from this video" |

All three work in 9:16 (Reels, TikTok, Shorts) and 16:9 (YouTube), in many languages.

## Install

```bash
git clone https://github.com/Dreamious/skill-toolkit.git
mkdir -p ~/.claude/skills
cp -R skill-toolkit/explainer-video skill-toolkit/stickman-video skill-toolkit/short-clips ~/.claude/skills/
```

Start a new Claude Code session and ask for a video. To install only one skill, copy only its folder.

### Codex

Codex reads the same skills from a different folder:

```bash
mkdir -p ~/.agents/skills
cp -R skill-toolkit/explainer-video skill-toolkit/stickman-video skill-toolkit/short-clips ~/.agents/skills/
```

Start a new Codex session. Codex keeps internet access off by default, so allow it when asked: the narration, and the speech model on first use, come from the internet.

## Requirements

- Python 3 and [ffmpeg](https://ffmpeg.org) (on a Mac: `brew install ffmpeg`)
- The Python packages each skill needs. Claude or Codex checks for them on first use; the list is in the Setup section of each `SKILL.md`.
- If `pip install` answers "externally managed environment", ask it to install the packages in a virtual environment.

## Good to know

- `explainer-video` and `stickman-video` use Microsoft's online voices through `edge-tts`, so the narration text is sent to that service.
- `short-clips` transcribes and edits on your computer. It downloads a speech model once (about 500 MB).
- `short-clips` works best with one person talking to one camera. Read the captions before you publish: names are sometimes misheard.
- Remotion is an optional render engine with its own licence. Check its terms if you use it in a company.

## License

[MIT](LICENSE)
