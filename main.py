#!/usr/bin/env python3
"""Astral Age — make.fun entrypoint (program/v1).

The video was made before entry, on the author's own machine, by
make_video.py in this repository (fully procedural artwork and
synthesized audio; nothing borrowed). This program only hands in the
judging sheet: it copies keyframes.jpg — the 8-still sheet made from
video.mp4 with the competition's exact ffmpeg commands — to the
grader's output directory and prints that path.

Standard library only; no network, no secrets.
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    src = os.path.join(HERE, "keyframes.jpg")
    if not os.path.isfile(src):
        raise SystemExit(f"missing judging sheet: {src}")
    dst = os.path.join(out_dir, "entry.png")
    shutil.copyfile(src, dst)
    os.chmod(dst, 0o644)
    print(dst)


if __name__ == "__main__":
    main()
