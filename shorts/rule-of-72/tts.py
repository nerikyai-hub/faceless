"""Generate the voiceover, one WAV per line, into build/vo/.

Usage: python tts.py MODEL_DIR [VOICE] [SPEED]   (defaults: am_michael 1.15)
"""
import json, os, sys, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
M = sys.argv[1]
voice = sys.argv[2] if len(sys.argv) > 2 else "am_michael"
speed = float(sys.argv[3]) if len(sys.argv) > 3 else 1.15
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build", "vo")
os.makedirs(OUT, exist_ok=True)
k = Kokoro(f"{M}/kokoro-v1.0.int8.onnx", f"{M}/voices-v1.0.bin")
lines = [
 "Your savings, at half a percent, take a hundred and forty-four years to double.",
 "Your credit card debt? Three.",
 "Why do you lose?",
 "It's one number. Seventy-two.",
 "Divide seventy-two by your interest rate. That's the years until it doubles.",
 "Savings at half a percent. A hundred and forty-four years.",
 "A credit card at twenty-four percent. Three years. Money you owe.",
 "Same math. One works for you. One works against you.",
 "Now check your own rate. Because your savings...",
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
