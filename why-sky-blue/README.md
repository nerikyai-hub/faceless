# Why Is the Sky Blue? (60 s YouTube Short)

- `why-sky-blue-short.mp4`: final video, 1080x1920, 30 fps, 60 s, voiceover normalized to -14 LUFS
- `script.json`: narration lines (one per scene)
- `tts.py`: offline Kokoro voice (`af_heart`, 1.12x speed). Writes `narration.wav` and `timing.json`
- `scene.html`: flat-vector canvas animation. Each visual pops in on the word that mentions it
- `render.js`: Playwright frame renderer (`node render.js timing.json frames/ 30`)

Rebuild: run tts.py, then render.js, then encode the frames and narration.wav with ffmpeg (see the commit message).
