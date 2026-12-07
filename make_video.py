#!/usr/bin/env python3
"""Astral Age — pilot video generator (run on the author's own machine).

Builds a 36 s vertical (720x1280, 24 fps) MP4, `video.mp4`, plus the
8-still judging sheet `keyframes.jpg`, from fully procedural, original
artwork and synthesized audio. Everything is generated in code: nebula
skies, chrome geometry, glowing sigils and a hooded traveller; the
soundtrack is a slow synth-pad chord progression synthesized with numpy.

Deterministic: fixed seeds everywhere, so re-running this script on the
same machine reproduces the same video.

Usage:
    python3 make_video.py            # writes video.mp4 + keyframes.jpg
"""
from __future__ import annotations

import math
import os
import random
import struct
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SEED = 20261207
W, H = 720, 1280          # vertical frame
OW, OH = 800, 1422        # overscan canvas (slow push-in / drift)
FPS = 24
DURATION = 36.0
NFRAMES = int(DURATION * FPS)
SCENE_LEN = 9.0           # 4 scenes x 9 s
OUT_MP4 = "video.mp4"
OUT_SHEET = "keyframes.jpg"
AUDIO_SR = 22050

rng = random.Random(SEED)
np_rng = np.random.default_rng(SEED)

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


# ---------------------------------------------------------------- colours
def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


# ---------------------------------------------------------------- nebula
def nebula_base(palette, blobs=16, stars=650):
    """Procedural nebula sky as a PIL RGB image (overscan size)."""
    yy, xx = np.mgrid[0:OH, 0:OW].astype(np.float32)
    top = np.array(palette[0], np.float32)
    mid = np.array(palette[1], np.float32)
    bot = np.array(palette[2], np.float32)
    t = (yy / OH)[:, :, None]
    img = np.where(t < 0.55,
                   top + (mid - top) * (t / 0.55),
                   mid + (bot - mid) * ((t - 0.55) / 0.45))
    for _ in range(blobs):
        cx = np_rng.uniform(0, OW)
        cy = np_rng.uniform(0, OH)
        sx = np_rng.uniform(90, 320)
        sy = np_rng.uniform(60, 220)
        col = np.array(palette[rng.randint(3, len(palette) - 1)], np.float32)
        amp = np_rng.uniform(0.25, 0.75)
        g = np.exp(-(((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2))
        img += g[:, :, None] * col[None, None, :] * amp
    img = np.clip(img, 0, 255)
    out = Image.fromarray(img.astype(np.uint8), "RGB")
    d = ImageDraw.Draw(out, "RGBA")
    for _ in range(stars):
        x = rng.randint(0, OW - 1)
        y = rng.randint(0, OH - 1)
        b = rng.randint(120, 255)
        r = 1 if rng.random() < 0.85 else 2
        d.ellipse([x - r, y - r, x + r, y + r], fill=(b, b, min(255, b + 20), 255))
        if rng.random() < 0.06:  # bright star with a cross flare
            d.line([x - 6, y, x + 6, y], fill=(b, b, 255, 180), width=1)
            d.line([x, y - 6, x, y + 6], fill=(b, b, 255, 180), width=1)
    # vignette
    vig = np.zeros((OH, OW), np.float32)
    dx = (xx - OW / 2) / (OW / 2)
    dy = (yy - OH / 2) / (OH / 2)
    vig = 1.0 - 0.28 * np.clip(dx ** 2 + dy ** 2, 0, 1)
    arr = np.asarray(out).astype(np.float32) * vig[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


# ---------------------------------------------------------------- sigils
def sigil_layer(size, colour=(150, 240, 255), glow=(90, 160, 255)):
    """Glowing concentric sigil: rings, radial ticks, triangles, dots."""
    s = size
    layer = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = s // 2
    for r, wdt in ((s * 0.48, 3), (s * 0.40, 2), (s * 0.30, 2), (s * 0.16, 3)):
        d.ellipse([c - r, c - r, c + r, c + r], outline=colour + (230,), width=wdt)
    for k in range(24):
        a = 2 * math.pi * k / 24
        r0, r1 = s * 0.40, s * 0.48
        d.line([c + r0 * math.cos(a), c + r0 * math.sin(a),
                c + r1 * math.cos(a), c + r1 * math.sin(a)],
               fill=colour + (200,), width=2)
    for k in range(8):  # triangles on the middle ring
        a = 2 * math.pi * k / 8 + math.pi / 8
        r = s * 0.35
        x, y = c + r * math.cos(a), c + r * math.sin(a)
        d.polygon([(x, y - 9), (x - 8, y + 7), (x + 8, y + 7)],
                  fill=colour + (220,))
    for k in range(12):  # dots on the inner ring
        a = 2 * math.pi * k / 12
        r = s * 0.23
        x, y = c + r * math.cos(a), c + r * math.sin(a)
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=colour + (255,))
    d.ellipse([c - 6, c - 6, c + 6, c + 6], fill=(255, 255, 255, 255))
    glow_img = layer.filter(ImageFilter.GaussianBlur(10))
    base = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    base = Image.alpha_composite(base, glow_img)
    base = Image.alpha_composite(base, layer)
    return base


# ---------------------------------------------------------------- chrome
def chrome_sphere(size):
    """Metallic sphere shaded with numpy (silver-blue, hot rim)."""
    s = size
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    cx = cy = s / 2.0
    r = s / 2.0 - 2
    dx = (xx - cx) / r
    dy = (yy - cy) / r
    dist2 = dx ** 2 + dy ** 2
    mask = dist2 <= 1.0
    nz = np.sqrt(np.clip(1 - dist2, 0, 1))
    lx, ly, lz = -0.55, -0.65, 0.55
    diff = np.clip(dx * lx + dy * ly + nz * lz, 0, 1)
    spec = np.clip(dx * 0.4 + dy * 0.3 + nz * 0.9, 0, 1) ** 24
    rim = np.clip(1 - nz, 0, 1) ** 2
    base = np.array([176, 196, 224], np.float32)
    dark = np.array([38, 52, 84], np.float32)
    col = dark + (base - dark) * diff[:, :, None]
    col += spec[:, :, None] * 140
    col += rim[:, :, None] * np.array([120, 170, 255], np.float32) * 0.8
    # reflected nebula band across the middle
    band = np.exp(-((dy - 0.15) ** 2) / 0.02) * 0.5
    col += band[:, :, None] * np.array([200, 90, 200], np.float32)
    alpha = np.where(mask, 255, 0).astype(np.uint8)
    arr = np.clip(col, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, "RGB").convert("RGBA")
    img.putalpha(Image.fromarray(alpha, "L"))
    return img


def crystal(x, y, w, h, colour):
    """One faceted crystal spire as an RGBA layer (drawn on the fly)."""
    layer = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    tip = (x, y - h)
    left = (x - w // 2, y)
    right = (x + w // 2, y)
    mid = (x, y - int(h * 0.55))
    d.polygon([tip, mid, left], fill=lerp(colour, (255, 255, 255), 0.25) + (235,))
    d.polygon([tip, right, mid], fill=colour + (235,))
    d.polygon([mid, left, (x - w // 2, y + 40), (x, y + 40)],
              fill=lerp(colour, (0, 0, 0), 0.35) + (235,))
    d.line([tip, mid], fill=(255, 255, 255, 200), width=2)
    return layer


# ---------------------------------------------------------------- traveller
def traveller_layer(height, rim=(168, 120, 255)):
    """Hooded traveller silhouette (RGBA), staff with a glowing orb."""
    w = int(height * 0.42)
    layer = Image.new("RGBA", (w, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = w // 2
    top = int(height * 0.02)
    # rim-light copy, offset up-left
    def cloak(dx, dy, fill):
        pts = [(cx - 52 + dx, top + 150 + dy), (cx - 30 + dx, top + 60 + dy),
               (cx + 30 + dx, top + 60 + dy), (cx + 52 + dx, top + 150 + dy),
               (cx + 96 + dx, height - 8 + dy), (cx - 96 + dx, height - 8 + dy)]
        d.polygon(pts, fill=fill)
    cloak(-4, -3, rim + (255,))
    cloak(0, 0, (8, 6, 18, 255))
    # hood
    d.ellipse([cx - 46, top, cx + 46, top + 92], fill=rim + (255,))
    d.ellipse([cx - 40, top + 5, cx + 40, top + 86], fill=(8, 6, 18, 255))
    # face shadow with two glowing eyes
    d.ellipse([cx - 24, top + 30, cx + 24, top + 74], fill=(2, 2, 6, 255))
    for ex in (-10, 10):
        d.ellipse([cx + ex - 3, top + 50, cx + ex + 3, top + 56],
                  fill=(150, 240, 255, 255))
    # staff + orb (right hand)
    sx = cx + 78
    d.line([sx, top + 130, sx, height - 30], fill=(30, 22, 48, 255), width=7)
    orb = Image.new("RGBA", (90, 90), (0, 0, 0, 0))
    od = ImageDraw.Draw(orb)
    od.ellipse([15, 15, 75, 75], fill=(140, 220, 255, 90))
    od.ellipse([25, 25, 65, 65], fill=(200, 245, 255, 220))
    od.ellipse([33, 33, 57, 57], fill=(255, 255, 255, 255))
    orb = orb.filter(ImageFilter.GaussianBlur(4))
    layer.alpha_composite(orb, (sx - 45, top + 88))
    return layer


# ---------------------------------------------------------------- scenes
PALETTES = [
    [(10, 6, 34), (38, 16, 78), (14, 8, 40), (150, 60, 200), (60, 200, 230), (255, 110, 190)],
    [(8, 10, 40), (20, 30, 90), (10, 8, 34), (90, 140, 255), (200, 80, 220), (80, 230, 220)],
    [(12, 6, 30), (46, 18, 70), (10, 14, 44), (170, 70, 210), (70, 210, 220), (255, 120, 160)],
    [(10, 6, 34), (38, 16, 78), (14, 8, 40), (150, 60, 200), (60, 200, 230), (255, 110, 190)],
]

SIGIL = sigil_layer(560)
SIGIL_SMALL = sigil_layer(360)
SPHERE = chrome_sphere(420)
TRAVELLER = traveller_layer(760)
TRAVELLER_SMALL = traveller_layer(300)
TRAVELLER_MED = traveller_layer(430)

SCENE_BG = [nebula_base(p) for p in PALETTES]

# ground ridge silhouette (shared by scenes 3 and 4, drawn once)
def ridge_layer():
    layer = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pts = [(0, OH), (0, OH - 180)]
    x = 0
    while x < OW:
        pts.append((x, OH - rng.randint(150, 260)))
        x += rng.randint(60, 140)
    pts += [(OW, OH - 170), (OW, OH)]
    d.polygon(pts, fill=(6, 5, 16, 255))
    return layer

RIDGE = ridge_layer()
CRYSTALS = [crystal(x, OH - 190, w, h, c) for x, w, h, c in
            [(120, 70, 260, (120, 90, 220)), (300, 56, 340, (90, 200, 230)),
             (640, 80, 300, (200, 90, 200)), (740, 50, 210, (90, 200, 230))]]


def crop_window(frame_idx, scene_idx):
    """Slow push-in / drift: a moving crop of the overscan canvas."""
    t = frame_idx / NFRAMES
    scale = 1.0 - 0.06 * (frame_idx / NFRAMES)          # gentle zoom in
    cw, ch = int(W / scale), int(H / scale)
    cw = min(cw, OW)
    ch = min(ch, OH)
    drift = int(18 * math.sin(2 * math.pi * (frame_idx / NFRAMES) * 2 + scene_idx))
    x0 = (OW - cw) // 2 + drift
    y0 = (OH - ch) // 2
    return (max(0, x0), max(0, y0), min(OW, x0 + cw), min(OH, y0 + ch))


def render_frame(i):
    """One 720x1280 RGB frame (numpy uint8)."""
    t = i / FPS
    scene = min(3, int(t // SCENE_LEN))
    local = t - scene * SCENE_LEN          # seconds inside the scene
    base = SCENE_BG[scene].convert("RGBA")
    frame = Image.new("RGBA", (OW, OH), (0, 0, 0, 255))
    frame.alpha_composite(base)

    if scene == 0:      # ARRIVAL — traveller appears before a great sigil
        sig = SIGIL.rotate(6 * t, resample=Image.BICUBIC, center=(280, 280))
        frame.alpha_composite(sig, (120, 260))
        bob = int(6 * math.sin(2 * math.pi * t / 3))
        frame.alpha_composite(TRAVELLER, ((OW - TRAVELLER.width) // 2, 470 + bob))
    elif scene == 1:    # CHROME — sphere, torus and orbiting sigils
        glow = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([140, 700, 660, 1220], fill=(70, 40, 140, 90))
        frame.alpha_composite(glow.filter(ImageFilter.GaussianBlur(60)))
        frame.alpha_composite(SPHERE, (190, 420))
        d = ImageDraw.Draw(frame)
        for k, (rx, ry, col) in enumerate(((300, 90, (200, 220, 255)),
                                           (330, 110, (150, 240, 255)))):
            d.ellipse([400 - rx, 630 - ry, 400 + rx, 630 + ry],
                      outline=col + (200,), width=5)
        sig = SIGIL_SMALL.rotate(-14 * t, resample=Image.BICUBIC,
                                 center=(180, 180))
        frame.alpha_composite(sig, (430, 180))
        sig2 = SIGIL_SMALL.rotate(10 * t, resample=Image.BICUBIC,
                                  center=(180, 180))
        frame.alpha_composite(sig2.resize((220, 220)), (60, 900))
    elif scene == 2:    # JOURNEY — traveller walks the ridge, crystals glow
        for c in CRYSTALS:
            frame.alpha_composite(c)
        frame.alpha_composite(RIDGE)
        # shooting star
        sx = int(OW - local * 130)
        sy = int(180 + local * 42)
        if 0 < sx < OW:
            d = ImageDraw.Draw(frame)
            d.line([sx, sy, sx + 70, sy - 26], fill=(255, 255, 255, 220), width=3)
        bob = abs(int(10 * math.sin(2 * math.pi * local / 0.9)))
        x = int(90 + local * 52)
        # soft halo so the dark silhouette reads against the ridge
        halo = Image.new("RGBA", (OW, OH), (0, 0, 0, 0))
        hd = ImageDraw.Draw(halo)
        hd.ellipse([x - 40, OH - 640, x + 260, OH - 140],
                   fill=(120, 80, 220, 70))
        frame.alpha_composite(halo.filter(ImageFilter.GaussianBlur(50)))
        frame.alpha_composite(TRAVELLER_MED, (x, OH - 620 - bob))
    else:               # RETURN — traveller again, sigil halo, title
        sig = SIGIL.rotate(4 * t, resample=Image.BICUBIC, center=(280, 280))
        frame.alpha_composite(sig, (120, 200))
        bob = int(6 * math.sin(2 * math.pi * t / 3))
        frame.alpha_composite(TRAVELLER, ((OW - TRAVELLER.width) // 2, 470 + bob))
        for c in CRYSTALS:
            frame.alpha_composite(c)
        frame.alpha_composite(RIDGE)
        if local > 5.0:  # title fades in over the last 4 s
            a = min(255, int(255 * (local - 5.0) / 1.5))
            title = Image.new("RGBA", (OW, 200), (0, 0, 0, 0))
            td = ImageDraw.Draw(title)
            f1 = ImageFont.truetype(FONT_BOLD, 64)
            f2 = ImageFont.truetype(FONT_REG, 30)
            s1 = "A S T R A L   A G E"
            s2 = "a pilot in star magic"
            for f, s, y in ((f1, s1, 20), (f2, s2, 110)):
                bw = td.textlength(s, font=f)
                td.text(((OW - bw) / 2, y), s, font=f,
                        fill=(235, 225, 255, a))
            frame.alpha_composite(title, (0, OH - 330))

    # twinkling star glints
    d = ImageDraw.Draw(frame)
    for k in range(14):
        gx = (k * 173 + 41) % OW
        gy = (k * 311 + 97) % (OH - 300)
        a = int(120 + 120 * math.sin(2 * math.pi * t / 1.7 + k))
        d.line([gx - 5, gy, gx + 5, gy], fill=(255, 255, 255, max(0, a)), width=1)
        d.line([gx, gy - 5, gx, gy + 5], fill=(255, 255, 255, max(0, a)), width=1)

    # scene crossfade (0.6 s) — blend with the previous scene's still
    if scene > 0 and local < 0.6:
        prev = render_frame_static(scene - 1, t)
        frame = Image.blend(prev, frame, local / 0.6)

    x0, y0, x1, y1 = crop_window(i, scene)
    frame = frame.crop((x0, y0, x1, y1)).resize((W, H), Image.LANCZOS)
    return np.asarray(frame.convert("RGB"))


def render_frame_static(scene, t):
    """Cheap stand-in of a scene for crossfades (no motion layers)."""
    base = SCENE_BG[scene].convert("RGBA")
    frame = Image.new("RGBA", (OW, OH), (0, 0, 0, 255))
    frame.alpha_composite(base)
    if scene == 0:
        frame.alpha_composite(SIGIL, (120, 260))
        frame.alpha_composite(TRAVELLER, ((OW - TRAVELLER.width) // 2, 470))
    elif scene == 1:
        frame.alpha_composite(SPHERE, (190, 420))
    elif scene == 2:
        for c in CRYSTALS:
            frame.alpha_composite(c)
        frame.alpha_composite(RIDGE)
    return frame


# ---------------------------------------------------------------- audio
def synth_audio(path):
    """Slow synth-pad chord progression, 16-bit mono WAV."""
    sr = AUDIO_SR
    n = int(DURATION * sr)
    t = np.arange(n) / sr
    chords = [  # (Hz) Am9 — Fmaj7 — Cmaj7 — Gadd9, one per 9 s scene
        [110.0, 130.81, 164.81, 246.94],
        [87.31, 110.0, 130.81, 164.81],
        [130.81, 164.81, 196.0, 246.94],
        [98.0, 123.47, 146.83, 220.0],
    ]
    sig = np.zeros(n, np.float32)
    for ci, chord in enumerate(chords):
        s0 = int(ci * SCENE_LEN * sr)
        s1 = int(min(n, (ci + 1) * SCENE_LEN * sr + sr))  # 1 s overlap
        seg = t[s0:s1] - t[s0]
        env = np.minimum(1.0, seg / 2.5) * np.clip((s1 - s0) / sr - seg, 0, 1.5) / 1.5
        env = np.clip(env, 0, 1)
        for f in chord:
            sig[s0:s1] += (np.sin(2 * np.pi * f * t[s0:s1]) * 0.20
                           + np.sin(2 * np.pi * f * 2 * t[s0:s1]) * 0.07
                           + np.sin(2 * np.pi * f * 0.5 * t[s0:s1]) * 0.12)
        # shimmer: quiet high octave, slow tremolo
        shim = np.sin(2 * np.pi * chord[3] * 4 * t[s0:s1])
        shim *= 0.05 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * t[s0:s1]))
        sig[s0:s1] += shim * env
        sig[s0:s1] *= env
    sig = sig / np.max(np.abs(sig)) * 0.7
    pcm = (sig * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


# ---------------------------------------------------------------- encode
def encode():
    wav = "/tmp/astral-age-audio.wav"
    synth_audio(wav)
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "pipe:0",
           "-i", wav,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium", "-movflags", "+faststart",
           "-c:a", "aac", "-b:a", "128k", "-shortest",
           "-metadata", "creation_time=2026-12-07T00:00:00Z",
           OUT_MP4]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(NFRAMES):
        proc.stdin.write(render_frame(i).tobytes())
        if i % 120 == 0:
            print(f"frame {i}/{NFRAMES}", flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg failed with code {proc.returncode}")
    os.remove(wav)
    print("wrote", OUT_MP4, os.path.getsize(OUT_MP4), "bytes")


def make_sheet():
    import shutil
    tmp = "/tmp/astral-stills"
    os.makedirs(tmp, exist_ok=True)
    d = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", OUT_MP4]).decode().strip()
    for i in range(8):
        t = (i + 0.5) * float(d) / 8
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}",
                        "-i", OUT_MP4, "-frames:v", "1",
                        "-vf", "scale=248:441:force_original_aspect_ratio=decrease,"
                               "pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
                        f"{tmp}/still-{i}.png"], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/still-%d.png",
                    "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1",
                    "-q:v", "3", OUT_SHEET], check=True)
    print("wrote", OUT_SHEET, os.path.getsize(OUT_SHEET), "bytes")


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    encode()
    make_sheet()
