"""Generate narration with Kokoro (offline). Usage: python tts.py MODEL.onnx VOICES_DIR OUTDIR"""
import json, sys, os, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
model, vdir, out = sys.argv[1:4]
VOICE, SPEED, GAP = "af_heart", 1.12, 0.35
os.makedirs(out, exist_ok=True)
vfile = os.path.join(out, "voices.npz")
np.savez(vfile, **{VOICE: np.fromfile(os.path.join(vdir, VOICE + ".bin"), dtype=np.float32).reshape(-1, 1, 256)})
k = Kokoro(model, vfile)
lines = json.load(open(os.path.join(os.path.dirname(__file__), "script.json")))
chunks, t, sr = [], 0.4, 24000
chunks.append(np.zeros(int(0.4 * sr), np.float32))
timing = []
for ln in lines:
    a, sr = k.create(ln["text"], voice=VOICE, speed=SPEED, lang="en-us")
    timing.append({"id": ln["id"], "start": round(t, 3), "end": round(t + len(a) / sr, 3)})
    chunks += [a.astype(np.float32), np.zeros(int(GAP * sr), np.float32)]
    t += len(a) / sr + GAP
audio = np.concatenate(chunks)
sf.write(os.path.join(out, "narration.wav"), audio, sr)
json.dump({"duration": round(len(audio) / sr, 3), "scenes": timing}, open(os.path.join(out, "timing.json"), "w"), indent=1)
print(json.dumps(timing, indent=0), len(audio) / sr)
