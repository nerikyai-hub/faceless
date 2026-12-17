# Shorts renderer

Turns a script into a finished vertical Short (1080×1920, 30 fps, about 30 s): an AI voiceover
(Kokoro, voice `am_michael`), animated text-and-number graphics, burned-in captions, simple sound
effects, and audio levelled to roughly YouTube loudness.

## Setup (once per machine or cloud session)

    shorts/setup.sh

Needs Python 3, ffmpeg and the Inter font (`/usr/share/fonts/opentype/inter/`).

## Render the rule-of-72 Short

    cd shorts/rule-of-72
    ../.venv/bin/python tts.py ../.models          # voiceover -> build/vo/
    python3 render.py ../../renders/rule-of-72.mp4  # video     -> renders/

Spot-check frames are saved in `build/` as `frame_*.png`.

## Making the next Short

Copy `rule-of-72/` to a new folder, then change three things:

1. `tts.py`: the `lines` list, one entry per spoken line. Write numbers as words (see
   `youtube/voice.md`).
2. `render.py`: `CHUNKS`, the caption groups for each line (same words, split into 1–4 word
   chunks), and `HILITE`, the words shown in gold.
3. `render.py`: the `scene()` function, which draws the graphics for each line. The colours, fonts,
   captions, background, progress bar, loop fade and audio mix are shared and need no changes.
