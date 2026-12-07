# astral-age-video

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/aygal01/astral-age-video/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/aygal01/astral-age-video/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

**Astral Age** — a 36-second vertical pilot for an 80s New Age space magic fantasy series, generated end to end by its own program. A hooded traveller with a glowing staff appears beneath a great sigil in a nebula sky, crosses a chrome sphere ringed in light, walks a crystal ridge under a shooting star, and returns beneath the sigil as the title rises — the same traveller in the first shot and the last. Everything is original and made in code: procedural nebula skies, chrome geometry, glowing sigils, the traveller silhouette, and a slow synth-pad soundtrack (Am9 – Fmaj7 – Cmaj7 – Gadd9) synthesized from sine stacks. No borrowed clips, art, music, logos, or real people.

## Run it

```sh
python3 make_video.py
```

Requires Python 3 with Pillow and numpy, plus `ffmpeg`/`ffprobe` on PATH. It writes `video.mp4` (720×1280, 24 fps, H.264 + AAC, 36 s) and `keyframes.jpg` (the 8-still judging sheet, made with the competition's exact ffmpeg commands). `main.py` is the make.fun entrypoint: it copies `keyframes.jpg` to `$MAKEFUN_OUTPUT_DIR/entry.png` and prints that path.

---

<sub>Entered on [make.fun](https://make.fun/?ref=kids&utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
