"""Generate the voiceover, one WAV per line, into build/vo/.

Usage: python tts.py MODEL_DIR [VOICE] [SPEED]   (defaults: am_michael 1.15)
"""
import json, os, sys, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
M = sys.argv[1]
voice = sys.argv[2] if len(sys.argv) > 2 else "am_michael"
speed = float(sys.argv[3]) if len(sys.argv) > 3 else 1.2
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build", "vo")
os.makedirs(OUT, exist_ok=True)
k = Kokoro(f"{M}/kokoro-v1.0.int8.onnx", f"{M}/voices-v1.0.bin")
lines = [
 "You owe two thousand dollars. Pay only the minimum, and you'll pay almost four thousand nine hundred before it's gone.",
 "Why?",
 "At twenty-four percent, two thirds of your first payment is just interest. And the minimum shrinks as you pay, so it drags on for almost twelve years.",
 "Three moves fix it.",
 "One. Pick a fixed amount, not the minimum. A hundred a month clears it in just over two years, with five hundred eighty in interest. Put it on autopay so you never miss one.",
 "Two. Call your card company and ask for a lower rate. Drop from twenty-four to eighteen percent, and that same hundred a month saves you almost two hundred more.",
 "Three. Look at a zero percent balance transfer. The fee is usually three to five percent. At three, that's sixty dollars, not five hundred eighty in interest. Just clear it before the intro rate ends.",
 "And stop adding new charges while you pay it down.",
 "Your statement shows this math. Look for the minimum payment warning. Because if you owe...",
]
meta = []
for i, t in enumerate(lines):
    a, sr = k.create(t, voice=voice, speed=speed, lang="en-us")
    # trim leading/trailing near-silence
    nz = np.where(np.abs(a) > 0.01)[0]
    a = a[max(0, nz[0]-600): nz[-1]+1500]
    sf.write(f"{OUT}/l{i}.wav", a, sr)
    meta.append({"i": i, "text": t, "dur": len(a)/sr})
json.dump({"sr": sr, "lines": meta}, open(f"{OUT}/meta.json", "w"), indent=1)
print(sum(m["dur"] for m in meta), [round(m["dur"],2) for m in meta])
