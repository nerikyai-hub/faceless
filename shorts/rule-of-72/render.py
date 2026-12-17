"""Render the 'Rule of 72' Short: 1080x1920, 30fps.

Usage: python3 render.py OUTPUT.mp4   (run tts.py first; reads build/vo/)
"""
import json, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "build")
VO = os.path.join(WORK, "vo")
os.makedirs(WORK, exist_ok=True)
OUT = sys.argv[1]
W, H, FPS = 1080, 1920, 30
FONT = "/usr/share/fonts/opentype/inter/"
_fc = {}
def F(size, w="Black"):
    k = (size, w)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(f"{FONT}InterDisplay-{w}.otf", size)
    return _fc[k]

BG = (9, 13, 20); PANEL = (18, 26, 38); EDGE = (40, 54, 74)
WHITE = (245, 247, 250); GREY = (140, 152, 170)
GREEN = (43, 214, 123); RED = (255, 77, 77); GOLD = (255, 210, 63)

# ---------- timeline ----------
meta = json.load(open(f"{VO}/meta.json"))
SR = meta["sr"]; lines = meta["lines"]
GAPS = [0.15, 0.15, 0.5, 0.45, 0.45, 0.45, 0.45, 0.45]
LEAD, TAIL = 0.2, 0.6
starts, t = [], LEAD
for i, l in enumerate(lines):
    starts.append(t)
    t += l["dur"] + (GAPS[i] if i < len(GAPS) else 0)
END = t + TAIL
ends = [s + l["dur"] for s, l in zip(starts, lines)]
NFR = int(round(END * FPS))
print(f"duration {END:.2f}s, {NFR} frames")

# ---------- captions: chunks of <=3 words, timed by character weight ----------
HILITE = {"hundred", "forty-four", "three", "seventy-two", "twenty-four", "half",
          "percent", "lose", "against", "for", "doubles", "double", "owe"}
CHUNKS = [
 ["Your savings,", "at half a percent,", "take a hundred", "and forty-four years", "to double."],
 ["Your credit card debt?", "Three."],
 ["Why do you lose?"],
 ["It's one number.", "Seventy-two."],
 ["Divide seventy-two", "by your interest rate.", "That's the years", "until it doubles."],
 ["Savings at", "half a percent.", "A hundred and", "forty-four years."],
 ["A credit card", "at twenty-four percent.", "Three years.", "Money you owe."],
 ["Same math.", "One works for you.", "One works", "against you."],
 ["Now check", "your own rate.", "Because your savings..."],
]
caps = []
for i, l in enumerate(lines):
    chunks = [c.replace("...", "\u2026").split() for c in CHUNKS[i]]
    weights = [sum(len(w) for w in c) + 3 for c in chunks]
    tot = sum(weights); t0 = starts[i]
    for c, wgt in zip(chunks, weights):
        d = l["dur"] * wgt / tot
        caps.append((t0, t0 + d, c)); t0 += d

def ease(x):  # ease-out cubic
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def back(x):  # ease-out back (overshoot)
    x = max(0.0, min(1.0, x)); c = 1.7
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2

# ---------- drawing helpers ----------
def text_img(s, size, color, weight="Black", tracking=0):
    f = F(size, weight)
    bbox = f.getbbox(s)
    w = bbox[2] - bbox[0] + 40 + tracking * len(s); h = bbox[3] - bbox[1] + 40
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if tracking:
        x = 20
        for ch in s:
            d.text((x, 20 - bbox[1]), ch, font=f, fill=color)
            x += f.getlength(ch) + tracking
    else:
        d.text((20 - bbox[0], 20 - bbox[1]), s, font=f, fill=color)
    return im

def paste_c(canvas, im, cx, cy, scale=1.0, alpha=1.0):
    if alpha <= 0.01 or scale <= 0.01: return
    if abs(scale - 1) > 0.01:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BICUBIC)
    if alpha < 0.99:
        a = im.getchannel("A").point(lambda v: int(v * alpha)); im = im.copy(); im.putalpha(a)
    canvas.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def txt(canvas, s, size, color, cx, cy, scale=1.0, alpha=1.0, weight="Black", tracking=0):
    paste_c(canvas, text_img(s, size, color, weight, tracking), cx, cy, scale, alpha)

def panel(d, box, edge=EDGE, fill=PANEL, r=36, width=3):
    d.rounded_rectangle(box, r, fill=fill, outline=edge, width=width)

def bar(d, x0, y, x1, frac, color, h=22):
    d.rounded_rectangle((x0, y, x1, y + h), h // 2, fill=(30, 40, 56))
    if frac > 0.002:
        d.rounded_rectangle((x0, y, x0 + max(h, (x1 - x0) * min(1, frac)), y + h), h // 2, fill=color)

def arrow(d, cx, cy, s, color, up=True):
    k = 1 if up else -1
    d.polygon([(cx, cy - k * s), (cx - s * 0.8, cy), (cx - s * 0.3, cy), (cx - s * 0.3, cy + k * s),
               (cx + s * 0.3, cy + k * s), (cx + s * 0.3, cy), (cx + s * 0.8, cy)], fill=color)

# ---------- background ----------
yy, xx = np.mgrid[0:H, 0:W]
r = np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H * 0.42) / H) ** 2)
g = np.clip(1 - r * 1.6, 0, 1)[..., None]
base = (np.array(BG) + g * np.array([14, 22, 34])).astype(np.uint8)
BASE = Image.fromarray(base, "RGB").convert("RGBA")

def background(t):
    im = BASE.copy()
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    off = (t * 18) % 90
    for x in range(-90, W + 90, 90):
        d.line((x + off, 0, x + off, H), fill=(255, 255, 255, 9), width=2)
    for y in range(-90, H + 90, 90):
        d.line((0, y + off, W, y + off), fill=(255, 255, 255, 9), width=2)
    im.alpha_composite(ov)
    return im

# ---------- scenes ----------
def loc(i, t):  # time into line i, and fraction of its duration
    return t - starts[i], (t - starts[i]) / lines[i]["dur"]

def hook_panels(c, d, t, dim=0.0):
    # panel A: savings crawl
    t0, _ = loc(0, t)
    a_in = ease(t0 / 0.35)
    ya = 330 + (1 - a_in) * 60
    panel(d, (90, ya, 990, ya + 400), edge=(30, 110, 70))
    txt(c, "SAVINGS  @  0.5%", 46, GREEN, 540, ya + 70, alpha=a_in, weight="Bold", tracking=4)
    n = round(144 * ease(max(0, t0) / 3.4))
    txt(c, f"{n}", 170, WHITE, 400, ya + 210, alpha=a_in)
    txt(c, "YEARS", 64, GREY, 690, ya + 235, alpha=a_in, weight="ExtraBold")
    bar(d, 150, ya + 320, 930, 0.04 + 0.08 * min(1, max(0, t0) / 8), GREEN)
    # panel B: debt sprint
    if t >= starts[1] - 0.05:
        t1, _ = loc(1, t)
        b_in = ease(t1 / 0.3)
        yb = 790 + (1 - b_in) * 60
        panel(d, (90, yb, 990, yb + 400), edge=(130, 40, 40))
        txt(c, "CREDIT CARD  @  24%", 46, RED, 540, yb + 70, alpha=b_in, weight="Bold", tracking=4)
        txt(c, "3", 170, WHITE, 400, yb + 210, scale=0.6 + 0.4 * back(t1 / 0.35), alpha=b_in)
        txt(c, "YEARS", 64, GREY, 690, yb + 235, alpha=b_in, weight="ExtraBold")
        bar(d, 150, yb + 320, 930, ease(t1 / 0.7), RED)
    if dim > 0:
        c.alpha_composite(Image.new("RGBA", (W, H), (5, 8, 12, int(170 * dim))))

def scene(c, t):
    d = ImageDraw.Draw(c)
    if t < starts[2]:
        hook_panels(c, d, t)
    elif t < starts[3]:
        t2, f = loc(2, t)
        sx = math.sin(t2 * 60) * 8 * max(0, 1 - t2 / 0.6)
        hook_panels(c, d, t, dim=ease(t2 / 0.25))
        txt(c, "WHY?", 260, GOLD, 540 + sx, 760, scale=back(t2 / 0.3))
    elif t < starts[4]:
        t3, f = loc(3, t)
        txt(c, "ONE NUMBER.", 80, GREY, 540, 520, alpha=ease(t3 / 0.25), weight="ExtraBold", tracking=6)
        slam = starts[3] + lines[3]["dur"] * 0.52
        if t >= slam:
            k = t - slam
            sc = 1 + 1.4 * (1 - ease(k / 0.18))
            glow = text_img("72", 520, GOLD).filter(ImageFilter.GaussianBlur(28))
            paste_c(c, glow, 540, 840, sc, 0.55)
            txt(c, "72", 520, GOLD, 540, 840, scale=sc)
            if k < 0.07:
                c.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(150 * (1 - k / 0.07)))))
    elif t < starts[5]:
        t4, f = loc(4, t)
        txt(c, "72", 300, GOLD, 540, 480, scale=0.85 + 0.15 * ease(t4 / 0.25))
        if f > 0.12: txt(c, "÷  YOUR RATE", 104, WHITE, 540, 730, alpha=ease((f - 0.12) / 0.12))
        if f > 0.52:
            k = ease((f - 0.52) / 0.12)
            d.line((210, 850, 870, 850), fill=(*GREY, 255), width=6)
            txt(c, "= YEARS", 104, WHITE, 540, 960, alpha=k)
            txt(c, "TO DOUBLE", 104, GOLD, 540, 1090, alpha=k)
    elif t < starts[6]:
        t5, f = loc(5, t)
        txt(c, "72  ÷  0.5", 140, GREEN, 540, 440, alpha=ease(t5 / 0.2))
        if f > 0.38:
            k = (f - 0.38) / 0.62
            txt(c, f"= {round(144 * ease(k / 0.6))} YEARS", 120, WHITE, 540, 640, alpha=ease(k / 0.15))
            panel(d, (190, 780, 890, 1140), edge=(30, 110, 70))
            txt(c, "DOUBLED BY", 44, GREY, 540, 850, weight="Bold", tracking=6)
            txt(c, f"{2026 + round(144 * ease(k / 0.85))}", 200, GREEN, 540, 1000)
    elif t < starts[7]:
        t6, f = loc(6, t)
        txt(c, "72  ÷  24", 140, RED, 540, 440, alpha=ease(t6 / 0.2))
        if f > 0.4:
            k = (f - 0.4) / 0.6
            txt(c, "= 3 YEARS", 120, WHITE, 540, 640, scale=back(k / 0.25))
            panel(d, (190, 780, 890, 1140), edge=(130, 40, 40))
            txt(c, "YOU OWE", 44, GREY, 540, 850, weight="Bold", tracking=6)
            v = 1000 + int(1000 * ease(k / 0.8))
            txt(c, f"${v:,}", 180, RED, 540, 1000)
    elif t < starts[8]:
        t7, f = loc(7, t)
        txt(c, "SAME MATH.", 120, WHITE, 540, 400, scale=0.9 + 0.1 * ease(t7 / 0.2))
        if f > 0.3:
            k = ease((f - 0.3) / 0.12)
            panel(d, (90, 560 + (1 - k) * 40, 990, 820 + (1 - k) * 40), edge=GREEN)
            arrow(d, 185, 690 + (1 - k) * 40, 62, GREEN, up=True)
            txt(c, "FOR YOU", 110, GREEN, 600, 690 + (1 - k) * 40, alpha=k)
        if f > 0.62:
            k = ease((f - 0.62) / 0.12)
            panel(d, (90, 870 + (1 - k) * 40, 990, 1130 + (1 - k) * 40), edge=RED)
            arrow(d, 185, 1000 + (1 - k) * 40, 62, RED, up=True)
            txt(c, "AGAINST YOU", 88, RED, 590, 1000 + (1 - k) * 40, alpha=k)
    else:
        t8, f = loc(8, t)
        txt(c, "CHECK YOUR", 110, WHITE, 540, 360, alpha=ease(t8 / 0.2))
        txt(c, "RATE", 200, GOLD, 540, 520, scale=back(t8 / 0.3))
        panel(d, (270, 680, 810, 1170), r=60, edge=(70, 84, 104), fill=(14, 20, 30))
        d.rounded_rectangle((470, 705, 610, 722), 8, fill=(40, 52, 70))
        blink = 0.55 + 0.45 * math.sin(t8 * 9)
        txt(c, "SAVINGS", 40, GREY, 540, 800, weight="Bold", tracking=4)
        txt(c, "?.??%", 96, GREEN, 540, 880, alpha=blink)
        txt(c, "CARD APR", 40, GREY, 540, 990, weight="Bold", tracking=4)
        txt(c, "??.??%", 96, RED, 540, 1070, alpha=blink)

# ---------- captions ----------
def caption(c, t):
    for a, b, words in caps:
        if a <= t < b + (0.25 if words[-1][-1] in ".?…" else 0):
            k = t - a
            f = F(92)
            parts = [(w.upper(), GOLD if w.lower().strip(".,?…") in HILITE else WHITE) for w in words]
            space = f.getlength(" ")
            total = sum(f.getlength(p) for p, _ in parts) + space * (len(parts) - 1)
            if total > 960: f = F(int(92 * 960 / total)); space = f.getlength(" ")
            total = sum(f.getlength(p) for p, _ in parts) + space * (len(parts) - 1)
            im = Image.new("RGBA", (int(total) + 60, 170), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            x = 30
            for p, col in parts:
                d.text((x, 30), p, font=f, fill=col, stroke_width=9, stroke_fill=(0, 0, 0))
                x += f.getlength(p) + space
            paste_c(c, im, 540, 1400, scale=0.82 + 0.18 * back(k / 0.14))
            return

def progress(c, t):
    d = ImageDraw.Draw(c)
    d.rectangle((0, 0, int(W * t / END), 10), fill=GOLD)

# ---------- render ----------
ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                       "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                       "-crf", "18", "-pix_fmt", "yuv420p", os.path.join(WORK, "video_only.mp4")],
                      stdin=subprocess.PIPE)
first = None
for n in range(NFR):
    t = n / FPS
    c = background(t)
    scene(c, t)
    caption(c, t)
    progress(c, t)
    if n == 0: first = c.copy()
    # loop: cross-fade back into the opening frame for the last 0.25s
    if t > END - 0.25 and first is not None:
        c = Image.blend(c, first, (t - (END - 0.25)) / 0.25)
    ff.stdin.write(c.convert("RGB").tobytes())
    if n in (int(0.6 * FPS), int(2.9 * FPS), int((starts[2] + 0.3) * FPS), int((starts[3] + 1.4) * FPS),
             int((starts[4] + 3.8) * FPS), int((starts[5] + 3.0) * FPS), int((starts[6] + 3.3) * FPS),
             int((starts[7] + 2.8) * FPS), int((starts[8] + 1.5) * FPS)):
        c.convert("RGB").resize((360, 640)).save(os.path.join(WORK, f"frame_{n:04d}.png"))
ff.stdin.close(); ff.wait()

# ---------- audio: VO + clock ticks + hits ----------
N = int(END * SR) + SR
mix = np.zeros(N, np.float32)
def place(sig, at, gain=1.0):
    i = int(at * SR); mix[i:i + len(sig)] += gain * sig[: max(0, N - i)]
def readwav(p):
    with wave.open(p) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    return a
for i in range(len(lines)):
    place(readwav(f"{VO}/l{i}.wav"), starts[i], 1.0)
rng = np.random.default_rng(7)
tick_len = int(0.03 * SR)
tick = rng.standard_normal(tick_len).astype(np.float32) * np.exp(-np.linspace(0, 9, tick_len))
tick = np.diff(tick, prepend=0)  # brighten
for k in range(int(END / 0.5)):
    place(tick, k * 0.5, 0.05 if k % 2 else 0.08)
# low boom on the 72 slam
bl = int(0.9 * SR); tt = np.arange(bl) / SR
boom = (np.sin(2 * np.pi * (55 * tt + 30 * (1 - np.exp(-tt * 8)) / 8)) * np.exp(-tt * 4.5)).astype(np.float32)
place(boom, starts[3] + lines[3]["dur"] * 0.52, 0.55)
# whooshes on scene changes
wl = int(0.35 * SR)
wh = rng.standard_normal(wl).astype(np.float32)
wh = np.convolve(wh, np.ones(12) / 12, "same") * np.sin(np.linspace(0, np.pi, wl)) ** 2
for i in (3, 4, 5, 6, 7, 8):
    place(wh, starts[i] - 0.2, 0.18)
mix = mix[: int(END * SR)]
mix /= max(1e-6, np.abs(mix).max()) / 0.95
with wave.open(os.path.join(WORK, "audio.wav"), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype(np.int16).tobytes())

subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(WORK, "video_only.mp4"),
                "-i", os.path.join(WORK, "audio.wav"), "-c:v", "copy",
                "-af", "loudnorm=I=-14:TP=-1.0:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-shortest", "-movflags", "+faststart", OUT], check=True)
print("wrote", OUT)
