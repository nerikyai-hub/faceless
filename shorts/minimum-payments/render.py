"""Render the 'Minimum payments' Short: 1080x1920, 30fps.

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
GAPS = [0.15, 0.3, 0.22, 0.22, 0.22, 0.22, 0.22]
LEAD, TAIL = 0.2, 0.5
starts, t = [], LEAD
for i, l in enumerate(lines):
    starts.append(t)
    t += l["dur"] + (GAPS[i] if i < len(GAPS) else 0)
END = t + TAIL
ends = [s + l["dur"] for s, l in zip(starts, lines)]
NFR = int(round(END * FPS))
print(f"duration {END:.2f}s, {NFR} frames")

# ---------- captions: chunks of <=3 words, timed by character weight ----------
HILITE = {"thousand", "minimum,", "minimum", "nine", "hundred", "twenty-four", "interest.",
          "interest", "twelve", "years.", "years", "two", "five", "eighty", "forty", "ten",
          "saved.", "warning.", "thirds"}
CHUNKS = [
 ["You owe", "two thousand dollars.", "Pay only", "the minimum,", "and you'll pay", "almost four thousand", "nine hundred", "before it's gone."],
 ["Why?"],
 ["At twenty-four percent,", "two thirds", "of your first payment", "is just interest."],
 ["And the minimum", "shrinks as you pay.", "So it drags on", "for almost twelve years."],
 ["Now pay a flat", "hundred dollars a month", "instead."],
 ["Done in just", "over two years.", "Five hundred eighty", "in interest."],
 ["About forty more", "a month.", "Almost ten years back.", "Over two thousand saved."],
 ["Check your statement", "for the minimum", "payment warning.", "Because if you owe..."],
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
# Example only: $2,000 at 24% APR, minimum = interest + 1% of balance, $25 floor.
def simulate(bal, apr, pay):
    r = apr / 12; out = [bal]; interest = 0.0
    while bal > 0.005 and len(out) < 400:
        i = bal * r; interest += i; p = min(pay(bal, i), bal + i); bal = bal + i - p; out.append(max(0, bal))
    return out, interest
MIN_CURVE, MIN_INT = simulate(2000, 0.24, lambda b, i: max(25, i + 0.01 * b))
FLAT_CURVE, FLAT_INT = simulate(2000, 0.24, lambda b, i: 100)
assert len(MIN_CURVE) - 1 == 143 and len(FLAT_CURVE) - 1 == 26, (len(MIN_CURVE), len(FLAT_CURVE))
assert round(MIN_INT) == 2887 and round(FLAT_INT) == 580, (MIN_INT, FLAT_INT)
FOOT = "Example: $2,000 at 24% APR. Minimum = interest + 1% of balance."

def loc(i, t):  # time into line i, and fraction of its duration
    return t - starts[i], (t - starts[i]) / lines[i]["dur"]

CX0, CX1, CY0, CY1 = 170, 940, 470, 1040   # chart box
def chart(c, d, min_frac, flat_frac, dim=0.0, labels=True):
    alpha = 1 - 0.75 * dim
    ac = lambda col: (*col, int(255 * alpha))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); o = ImageDraw.Draw(ov)
    o.line((CX0, CY1, CX1, CY1), fill=ac(GREY), width=4)
    o.line((CX0, CY0 - 20, CX0, CY1), fill=ac(GREY), width=4)
    for yr in (0, 4, 8, 12):
        x = CX0 + (CX1 - CX0) * yr / 12
        o.line((x, CY1, x, CY1 + 14), fill=ac(GREY), width=4)
        lab = f"{yr} YR" if yr else "0"
        o.text((x, CY1 + 44), lab, font=F(34, "Bold"), fill=ac(GREY), anchor="mm")
    o.text((CX0 - 18, CY0 - 20), "$2K", font=F(34, "Bold"), fill=ac(GREY), anchor="rm")
    def pts(curve, frac):
        n = max(2, int(len(curve) * min(1, frac)))
        return [(CX0 + (CX1 - CX0) * m / 144, CY1 - (CY1 - CY0) * v / 2000) for m, v in enumerate(curve[:n])]
    if min_frac > 0:
        p = pts(MIN_CURVE, min_frac); o.line(p, fill=ac(RED), width=10, joint="curve")
        o.ellipse((p[-1][0] - 13, p[-1][1] - 13, p[-1][0] + 13, p[-1][1] + 13), fill=ac(RED))
        if labels and min_frac >= 1:
            o.text((CX1 - 10, CY0 + 150), "MINIMUM", font=F(52, "Black"), fill=ac(RED), anchor="rm")
            o.text((CX1 - 10, CY0 + 215), "11.9 YEARS", font=F(44, "Bold"), fill=ac(WHITE), anchor="rm")
    if flat_frac > 0:
        p = pts(FLAT_CURVE, flat_frac); o.line(p, fill=ac(GREEN), width=10, joint="curve")
        o.ellipse((p[-1][0] - 13, p[-1][1] - 13, p[-1][0] + 13, p[-1][1] + 13), fill=ac(GREEN))
    c.alpha_composite(ov)
    txt(c, FOOT, 28, GREY, 540, 1170, alpha=alpha, weight="Medium")

def hook(c, d, t, dim=0.0):
    t0, f = loc(0, t)
    k = ease(t0 / 0.3)
    txt(c, "YOU OWE", 54, GREY, 540, 400, alpha=k, weight="Bold", tracking=8)
    txt(c, "$2,000", 220, WHITE, 540, 560, scale=0.9 + 0.1 * k, alpha=k)
    if f > 0.3:
        k2 = (f - 0.3) / 0.7
        txt(c, "PAY ONLY THE MINIMUM", 46, GREY, 540, 790, alpha=ease(k2 / 0.12), weight="Bold", tracking=4)
        txt(c, "YOU PAY BACK", 54, GREY, 540, 880, alpha=ease(k2 / 0.12), weight="Bold", tracking=8)
        v = 2000 + round(2887 * ease(min(1, k2 / 0.8)))
        txt(c, f"${v:,}", 220, RED, 540, 1040, alpha=ease(k2 / 0.1))
    if dim > 0:
        c.alpha_composite(Image.new("RGBA", (W, H), (5, 8, 12, int(170 * dim))))

def scene(c, t):
    d = ImageDraw.Draw(c)
    if t < starts[1]:
        hook(c, d, t)
    elif t < starts[2]:
        t1, f = loc(1, t)
        sx = math.sin(t1 * 60) * 8 * max(0, 1 - t1 / 0.6)
        hook(c, d, t if t < ends[0] else ends[0] - 0.001, dim=ease(t1 / 0.2))
        txt(c, "WHY?", 260, GOLD, 540 + sx, 760, scale=back(t1 / 0.25))
    elif t < starts[3]:
        t2, f = loc(2, t)
        txt(c, "YOUR FIRST PAYMENT", 52, GREY, 540, 420, alpha=ease(t2 / 0.2), weight="Bold", tracking=6)
        txt(c, "$60", 200, WHITE, 540, 580, scale=0.85 + 0.15 * back(t2 / 0.3))
        x0, x1, y0, y1 = 110, 970, 760, 900
        d.rounded_rectangle((x0, y0, x1, y1), 30, fill=(30, 40, 56))
        if f > 0.3:
            k = ease((f - 0.3) / 0.35)
            xm = x0 + (x1 - x0) * (2 / 3) * k
            d.rounded_rectangle((x0, y0, max(x0 + 60, xm), y1), 30, fill=RED)
            if k > 0.95:
                d.rounded_rectangle((xm + 8, y0, x1, y1), 30, fill=GREEN)
            txt(c, "$40 INTEREST", 58, RED, x0 + (x1 - x0) / 3, 980, alpha=k, weight="Black")
            txt(c, "$20 DEBT", 58, GREEN, x0 + (x1 - x0) * 5 / 6, 980, alpha=ease((f - 0.6) / 0.15), weight="Black")
        txt(c, FOOT, 28, GREY, 540, 1170, alpha=ease(t2 / 0.3), weight="Medium")
    elif t < starts[4]:
        t3, f = loc(3, t)
        txt(c, "PAYING THE MINIMUM", 52, RED, 540, 360, alpha=ease(t3 / 0.2), weight="Bold", tracking=6)
        chart(c, d, ease(f / 0.85), 0)
    elif t < starts[5]:
        t4, f = loc(4, t)
        chart(c, d, 1, 0, dim=ease(t4 / 0.25), labels=True)
        panel(d, (140, 560, 940, 900), edge=GREEN)
        txt(c, "PAY A FLAT", 54, GREY, 540, 640, alpha=ease(t4 / 0.2), weight="Bold", tracking=6)
        txt(c, "$100/MONTH", 118, GREEN, 540, 790, scale=back(t4 / 0.3))
    elif t < starts[6]:
        t5, f = loc(5, t)
        txt(c, "$100/MONTH", 64, GREEN, 540, 360, weight="Black")
        chart(c, d, 1, ease(f / 0.4))
        if f > 0.35:
            k = ease((f - 0.35) / 0.15)
            gx = CX0 + (CX1 - CX0) * 26 / 144
            txt(c, "26 MONTHS", 52, GREEN, gx + 190, CY1 - 90, alpha=k, weight="Black")
        if f > 0.55:
            k = ease((f - 0.55) / 0.15)
            panel(d, (110, 1230, 525, 1340), edge=GREEN, r=24)
            panel(d, (555, 1230, 970, 1340), edge=RED, r=24)
            txt(c, "$580 INTEREST", 42, GREEN, 317, 1285, alpha=k, weight="Black")
            txt(c, "$2,887 INTEREST", 42, RED, 762, 1285, alpha=k, weight="Black")
    elif t < starts[7]:
        t6, f = loc(6, t)
        txt(c, "+ ABOUT $40/MONTH", 70, WHITE, 540, 400, scale=0.9 + 0.1 * back(t6 / 0.25))
        if f > 0.28:
            k = (f - 0.28) / 0.72
            panel(d, (110, 520, 970, 790), edge=GREEN)
            mo = round(117 * ease(min(1, k / 0.5)))  # 143 - 26 months
            txt(c, f"{mo // 12} YRS {mo % 12} MOS", 110, GREEN, 540, 630, alpha=ease(k / 0.1))
            txt(c, "SOONER", 52, GREY, 540, 735, alpha=ease(k / 0.1), weight="Bold", tracking=8)
        if f > 0.6:
            k = (f - 0.6) / 0.4
            panel(d, (110, 840, 970, 1110), edge=GREEN)
            v = round(2307 * ease(min(1, k / 0.6)))
            txt(c, f"${v:,}", 130, GREEN, 540, 950, alpha=ease(k / 0.1))
            txt(c, "SAVED IN INTEREST", 52, GREY, 540, 1055, alpha=ease(k / 0.1), weight="Bold", tracking=6)
    else:
        t7, f = loc(7, t)
        k = ease(t7 / 0.3)
        y = 360 + (1 - k) * 80
        d.rounded_rectangle((160, y, 920, y + 820), 24, fill=(236, 238, 242))
        d.text((200, y + 50), "MONTHLY STATEMENT", font=F(40, "Black"), fill=(40, 48, 60))
        for j in range(4):
            d.rounded_rectangle((200, y + 130 + j * 52, 200 + (520 if j % 2 else 640), y + 156 + j * 52), 10, fill=(205, 210, 218))
        bx = (190, y + 380, 890, y + 760)
        hi = ease((f - 0.25) / 0.2)
        d.rounded_rectangle(bx, 18, fill=(255, 255, 255), outline=(int(205 + 50 * hi), int(210 * (1 - hi) + 210 * hi), int(218 - 155 * hi)), width=int(4 + 6 * hi))
        d.text((220, y + 410), "MINIMUM PAYMENT WARNING", font=F(38, "Black"), fill=(200, 40, 40))
        hdr = F(26, "Bold"); hc = (120, 128, 140)
        d.text((545, y + 475), "PAYOFF TIME", font=hdr, fill=hc)
        d.text((740, y + 475), "TOTAL PAID", font=hdr, fill=hc)
        # second row is what US statements show: the payment that clears it in 3 years
        rows = [("Minimum only", "11.9 yrs", "$4,887", (200, 40, 40)),
                ("$78/mo", "3 yrs", "$2,825", (20, 150, 80))]
        for j, (a_, b_, c_, col) in enumerate(rows):
            yy = y + 530 + j * 100
            d.text((220, yy), a_, font=F(36, "Bold"), fill=(40, 48, 60))
            d.text((545, yy), b_, font=F(36, "Bold"), fill=(40, 48, 60))
            d.text((740, yy), c_, font=F(36, "Black"), fill=col)
        txt(c, "MOCK-UP. YOURS SHOWS YOUR OWN NUMBERS.", 28, GREY, 540, 1230, weight="Medium")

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
    if any(n == int((starts[i] + off) * FPS) for i, off in ((0, 1.0), (0, 5.5), (1, 0.4), (2, 3.5), (3, 3.8), (4, 1.8), (5, 3.2), (6, 4.0), (7, 3.0))):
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
place(boom, starts[1], 0.55)
# whooshes on scene changes
wl = int(0.35 * SR)
wh = rng.standard_normal(wl).astype(np.float32)
wh = np.convolve(wh, np.ones(12) / 12, "same") * np.sin(np.linspace(0, np.pi, wl)) ** 2
for i in (2, 3, 4, 5, 6, 7):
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
