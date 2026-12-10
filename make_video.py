#!/usr/bin/env python3
"""Make the Astral Age pilot video (60 s, vertical 1080x1920) and its sheet.

Everything is drawn from scratch with Pillow: no borrowed art, no real
people, no existing characters. Eight scenes, one hooded traveller who
opens the video and returns in the last shot. Sound is a synth pad
generated with the standard library (layered sine chords).

Outputs (in this directory): scene-*.png, seg-*.mp4, pad.wav,
video.mp4 (H.264 + AAC, 60 s, vertical), keyframes.jpg (the judge's
sheet, made with the exact ffmpeg/ffprobe commands from the bounty).
Run: python3 make_video.py
"""
import math
import os
import random
import struct
import subprocess
import wave

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_LIGHT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(size, bold=True):
    return ImageFont.truetype(FONT if bold else FONT_LIGHT, size)


def gradient(top, bottom):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        r = int(top[0] + (bottom[0] - top[0]) * t)
        g = int(top[1] + (bottom[1] - top[1]) * t)
        b = int(top[2] + (bottom[2] - top[2]) * t)
        d.line([(0, y), (W, y)], fill=(r, g, b))
    return img


def stars(img, n, seed, ymax=None):
    rnd = random.Random(seed)
    d = ImageDraw.Draw(img)
    ymax = ymax or H
    for _ in range(n):
        x = rnd.randint(0, W - 1)
        y = rnd.randint(0, ymax - 1)
        r = rnd.choice([1, 1, 1, 2, 2, 3])
        b = rnd.randint(140, 255)
        c = (b, b, min(255, b + 20))
        d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        if r == 3:
            d.line([x - 6, y, x + 6, y], fill=(b, b, b), width=1)
            d.line([x, y - 6, x, y + 6], fill=(b, b, b), width=1)
    return img


def soft_blob(img, cx, cy, rad, col, blur=70, alpha=0.55):
    layer = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=col)
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    return Image.blend(img, layer, alpha)


def planet(img, cx, cy, r, col, ring=True):
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col + (255,))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 240, 200, 160), width=3)
    # shading: dark crescent
    d.ellipse([cx - r + r // 3, cy - r, cx + r, cy + r], fill=(0, 0, 10, 110))
    if ring:
        for w, a in [(10, 200), (6, 140), (3, 220)]:
            d.ellipse([cx - int(r * 1.7), cy - int(r * 0.42),
                       cx + int(r * 1.7), cy + int(r * 0.42)],
                      outline=(255, 220, 160, a), width=w)
    return img


def traveller(img, x, y, s=1.0, rim=(255, 190, 120)):
    """Hooded traveller silhouette, standing, facing away. (x, y) = feet."""
    d = ImageDraw.Draw(img, "RGBA")
    cloak = (12, 8, 26, 255)
    # cloak: flared robe
    d.polygon([(x - 52 * s, y), (x - 30 * s, y - 300 * s),
               (x - 18 * s, y - 380 * s), (x + 18 * s, y - 380 * s),
               (x + 30 * s, y - 300 * s), (x + 52 * s, y)],
              fill=cloak)
    # hood
    d.ellipse([x - 34 * s, y - 452 * s, x + 34 * s, y - 384 * s], fill=cloak)
    d.polygon([(x - 30 * s, y - 420 * s), (x, y - 470 * s),
               (x + 30 * s, y - 420 * s)], fill=cloak)
    # face shadow with two faint glowing eyes
    d.ellipse([x - 16 * s, y - 436 * s, x + 16 * s, y - 404 * s], fill=(2, 2, 8, 255))
    for ex in (-7, 7):
        d.ellipse([x + ex * s - 2, y - 424 * s, x + ex * s + 2, y - 420 * s],
                  fill=(255, 220, 140, 255))
    # rim light on the cloak's right edge
    d.line([x + 30 * s, y - 300 * s, x + 52 * s, y], fill=rim + (220,), width=3)
    d.arc([x - 34 * s, y - 452 * s, x + 34 * s, y - 384 * s],
          start=300, end=60, fill=rim + (220,), width=3)
    # staff with a glowing orb
    d.line([x + 62 * s, y - 420 * s, x + 62 * s, y], fill=(40, 30, 60, 255), width=5)
    d.ellipse([x + 62 * s - 13, y - 448 * s, x + 62 * s + 13, y - 422 * s],
              fill=(255, 220, 150, 255))
    return img


def crystal(img, x, y, w, h, col):
    d = ImageDraw.Draw(img, "RGBA")
    light = tuple(min(255, c + 70) for c in col)
    dark = tuple(max(0, c - 60) for c in col)
    d.polygon([(x, y - h), (x + w // 2, y - h // 3), (x, y)], fill=light + (255,))
    d.polygon([(x, y - h), (x - w // 2, y - h // 3), (x, y)], fill=dark + (255,))
    d.polygon([(x - w // 2, y - h // 3), (x, y), (x + w // 2, y - h // 3)],
              fill=col + (255,))
    return img


def sigil(img, cx, cy, r, col=(255, 210, 130)):
    d = ImageDraw.Draw(img, "RGBA")
    for rr, wdt in [(r, 5), (int(r * 0.82), 3), (int(r * 0.55), 3)]:
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=col + (230,), width=wdt)
    for k in range(12):
        a = math.pi * 2 * k / 12
        x1, y1 = cx + int(r * 0.55 * math.cos(a)), cy + int(r * 0.55 * math.sin(a))
        x2, y2 = cx + int(r * 0.82 * math.cos(a)), cy + int(r * 0.82 * math.sin(a))
        d.line([x1, y1, x2, y2], fill=col + (200,), width=3)
    for k in range(6):
        a = math.pi * 2 * k / 6 + 0.3
        x, y = cx + int(r * 0.68 * math.cos(a)), cy + int(r * 0.68 * math.sin(a))
        d.polygon([(x, y - 16), (x + 14, y + 10), (x - 14, y + 10)],
                  outline=col + (220,), width=3)
    d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=col + (255,))
    return img


def ground(img, y, col=(8, 6, 18)):
    d = ImageDraw.Draw(img)
    d.polygon([(0, y), (W, y - 60), (W, H), (0, H)], fill=col)
    return img


def title_text(img, text, y, size=92):
    d = ImageDraw.Draw(img, "RGBA")
    f = font(size)
    # letterspaced caps
    widths = [d.textlength(ch, font=f) for ch in text]
    total = sum(widths) + 18 * (len(text) - 1)
    x = (W - total) // 2
    for ch, wd in zip(text, widths):
        d.text((x, y), ch, font=f, fill=(255, 236, 190, 255))
        x += wd + 18
    d.line([(W // 2 - 180, y + size + 24), (W // 2 + 180, y + size + 24)],
           fill=(255, 210, 130, 200), width=3)
    return img


def scene_0():
    img = gradient((10, 6, 34), (58, 20, 88))
    img = soft_blob(img, 540, 560, 420, (150, 60, 180))
    img = soft_blob(img, 200, 1400, 380, (40, 90, 160))
    stars(img, 260, 11)
    planet(img, 540, 700, 300, (216, 130, 90))
    ground(img, 1500)
    traveller(img, 540, 1560, s=1.15)
    title_text(img, "ASTRAL AGE", 150)
    d = ImageDraw.Draw(img, "RGBA")
    d.text((540, 300), "a pilot in one minute of star magic",
           font=font(34, bold=False), fill=(220, 200, 255, 230), anchor="ma")
    return img


def scene_1():
    img = gradient((24, 8, 54), (120, 30, 110))
    img = soft_blob(img, 800, 500, 460, (190, 70, 150))
    img = soft_blob(img, 180, 1200, 400, (60, 40, 140))
    stars(img, 320, 22)
    d = ImageDraw.Draw(img)
    d.polygon([(0, 1560), (420, 1320), (760, 1480), (W, 1380), (W, H), (0, H)],
              fill=(14, 8, 30))
    traveller(img, 470, 1400, s=0.85)
    planet(img, 830, 330, 120, (140, 180, 230))
    return img


def scene_2():
    img = gradient((6, 26, 40), (20, 60, 90))
    img = soft_blob(img, 540, 900, 500, (30, 140, 160))
    stars(img, 220, 33)
    d = ImageDraw.Draw(img, "RGBA")
    # floating chrome rings
    for (cx, cy, rx, ry, wdt) in [(540, 700, 330, 130, 14), (540, 700, 230, 90, 8),
                                  (540, 1050, 260, 100, 10)]:
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
                  outline=(210, 225, 235, 230), width=wdt)
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
                  outline=(120, 160, 190, 160), width=3)
    # chrome tetrahedron
    d.polygon([(540, 480), (330, 880), (750, 880)], outline=(230, 240, 250, 240), width=8)
    d.line([540, 480, 540, 880], fill=(200, 220, 235, 200), width=4)
    d.line([330, 880, 750, 880], fill=(200, 220, 235, 200), width=4)
    ground(img, 1560)
    traveller(img, 540, 1620, s=0.9)
    return img


def scene_3():
    img = gradient((30, 6, 46), (90, 20, 70))
    img = soft_blob(img, 540, 800, 480, (200, 90, 60))
    stars(img, 240, 44)
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([240, 500, 840, 1100], fill=(255, 190, 90))
    glow = glow.filter(ImageFilter.GaussianBlur(60))
    img = Image.blend(img, glow, 0.5)
    sigil(img, 540, 800, 300)
    ground(img, 1560)
    traveller(img, 400, 1600, s=0.9)
    return img


def scene_4():
    img = gradient((8, 10, 44), (70, 24, 96))
    img = soft_blob(img, 300, 400, 380, (90, 60, 170))
    img = soft_blob(img, 850, 1300, 380, (40, 120, 150))
    stars(img, 280, 55)
    planet(img, 830, 300, 110, (190, 120, 200))
    planet(img, 220, 210, 60, (150, 200, 230), ring=False)
    ground(img, 1500)
    for (x, w, h, c) in [(180, 150, 420, (150, 110, 220)), (360, 110, 300, (120, 90, 200)),
                         (700, 170, 480, (170, 130, 235)), (900, 120, 330, (130, 100, 210)),
                         (540, 90, 240, (110, 80, 190))]:
        crystal(img, x, 1520, w, h, c)
    traveller(img, 540, 1560, s=0.8)
    return img


def scene_5():
    img = gradient((4, 8, 30), (16, 40, 80))
    img = soft_blob(img, 540, 900, 520, (60, 40, 150))
    stars(img, 300, 66)
    d = ImageDraw.Draw(img, "RGBA")
    # portal: concentric glowing rings
    for r, wdt, a in [(380, 26, 255), (300, 10, 220), (220, 6, 200), (140, 16, 255)]:
        d.ellipse([540 - r, 800 - r, 540 + r, 800 + r],
                  outline=(150, 220, 255, a), width=wdt)
    d.ellipse([540 - 120, 800 - 120, 540 + 120, 800 + 120], fill=(200, 235, 255, 255))
    d.ellipse([540 - 70, 800 - 70, 540 + 70, 800 + 70], fill=(255, 255, 255, 255))
    ground(img, 1560)
    traveller(img, 540, 1600, s=1.0)
    return img


def scene_6():
    img = gradient((6, 6, 28), (40, 16, 70))
    stars(img, 420, 77)
    d = ImageDraw.Draw(img, "RGBA")
    # constellation: the traveller's star-figure
    pts = [(200, 500), (380, 340), (560, 460), (760, 300), (900, 480),
           (700, 640), (460, 580), (300, 720)]
    for a, b in zip(pts, pts[1:]):
        d.line([a, b], fill=(255, 220, 150, 200), width=3)
    for (x, y) in pts:
        d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=(255, 240, 200, 255))
    d.ellipse([540 - 130, 1080 - 130, 540 + 130, 1080 + 130],
              outline=(255, 200, 120, 180), width=4)
    d.text((540, 1000), "follow the light home", font=font(40, bold=False),
           fill=(230, 210, 255, 230), anchor="ma")
    ground(img, 1560)
    traveller(img, 540, 1620, s=0.9)
    return img


def scene_7():
    img = gradient((16, 10, 44), (150, 70, 60))
    img = soft_blob(img, 540, 1500, 520, (255, 140, 60))
    img = soft_blob(img, 540, 300, 420, (120, 60, 160))
    stars(img, 200, 88)
    planet(img, 540, 680, 330, (235, 150, 80))
    ground(img, 1500)
    traveller(img, 540, 1560, s=1.15)
    title_text(img, "ASTRAL AGE", 150, size=80)
    d = ImageDraw.Draw(img, "RGBA")
    d.text((540, 290), "the traveller comes home",
           font=font(34, bold=False), fill=(255, 225, 190, 230), anchor="ma")
    return img


SCENES = [scene_0, scene_1, scene_2, scene_3, scene_4, scene_5, scene_6, scene_7]


def make_audio(path, seconds=60, sr=44100):
    # Slow synth pad: Am - F - C - G, 15 s each; layered sines + shimmer.
    chords = [
        [110.00, 130.81, 164.81, 220.00],  # Am
        [87.31, 130.81, 174.61, 220.00],   # F
        [130.81, 164.81, 196.00, 261.63],  # C
        [98.00, 146.83, 196.00, 246.94],   # G
    ]
    n = seconds * sr
    frames = bytearray()
    for i in range(n):
        t = i / sr
        ci = min(3, int(t // 15))
        chord = chords[ci]
        # slow crossfade at chord boundaries (2 s)
        loc = t % 15
        mix = 1.0
        env = min(1.0, loc / 2.0) if loc < 2 else 1.0
        if loc > 13:
            env = max(0.0, (15 - loc) / 2.0)
        v = 0.0
        for j, f in enumerate(chord):
            v += math.sin(2 * math.pi * f * t) * (0.22 if j == 0 else 0.12)
            v += math.sin(2 * math.pi * f * 2 * t) * 0.03
        # shimmer: high sine with slow vibrato
        v += math.sin(2 * math.pi * 880 * t + 2 * math.sin(2 * math.pi * 0.07 * t)) * 0.02
        # gentle master swell
        swell = 0.75 + 0.25 * math.sin(2 * math.pi * t / 30)
        # fade in/out
        fade = min(1.0, t / 3.0, (seconds - t) / 4.0)
        s = max(-1.0, min(1.0, v * env * swell * fade * 0.5))
        frames += struct.pack("<h", int(s * 32000))
        frames += struct.pack("<h", int(s * 32000))
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(bytes(frames))


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=HERE)


def main():
    os.chdir(HERE)
    for i, fn in enumerate(SCENES):
        p = f"scene-{i}.png"
        fn().save(p)
        print("drew", p)
    # 7.5 s slow zoom per scene, then concat
    for i in range(8):
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", f"scene-{i}.png",
             "-vf", "zoompan=z='min(zoom+0.00045,1.10)':d=225:s=1080x1920:fps=30",
             "-t", "7.5", "-c:v", "libx264", "-pix_fmt", "yuv420p", f"seg-{i}.mp4"])
    with open("concat.txt", "w") as f:
        for i in range(8):
            f.write(f"file 'seg-{i}.mp4'\n")
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
         "-i", "concat.txt", "-c", "copy", "video_raw.mp4"])
    make_audio("pad.wav")
    run(["ffmpeg", "-v", "error", "-y", "-i", "video_raw.mp4", "-i", "pad.wav",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", "video.mp4"])
    # the sheet, exactly as the bounty specifies
    d = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", "video.mp4"], text=True).strip()
    dur = float(d)
    print("video duration:", dur)
    for i in range(8):
        t = (i + 0.5) * dur / 8
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", "video.mp4",
             "-frames:v", "1", "-vf",
             "scale=248:441:force_original_aspect_ratio=decrease,"
             "pad=248:441:(ow-iw)/2:(oh-ih)/2:black", f"still-{i}.png"])
    run(["ffmpeg", "-v", "error", "-y", "-i", "still-%d.png", "-vf",
         "tile=4x2:padding=4:color=black", "-frames:v", "1", "-q:v", "3",
         "keyframes.jpg"])
    for i in range(8):
        os.remove(f"still-{i}.png")
    print("done: video.mp4 + keyframes.jpg")


if __name__ == "__main__":
    main()
