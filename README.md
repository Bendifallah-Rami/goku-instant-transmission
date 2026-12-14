# Goku Instant Transmission 🫰

Disappear from your webcam during meetings with Goku's *Instant Transmission*
gesture: put **two fingers (index + middle) on your forehead**, and you vanish
while the camera keeps streaming your room. Do it again and you teleport back.

It works with **Zoom, Google Meet, Microsoft Teams, Discord** and any other app
that lets you choose a camera. The app reads your real webcam, edits the video,
and sends it to a **virtual camera** that you select in the meeting app.

```
real webcam ──> goku (gesture + person removal + effect) ──> OBS Virtual Camera ──> Zoom / Meet / Teams
```

## How it works

1. **Gesture**: MediaPipe Hands and Face Mesh find your fingertips and your
   forehead. When index and middle fingers are extended, held together, and
   touching your forehead for about 0.3 s, the teleport fires.
2. **Background plate**: while you are visible, the app keeps learning what
   your room looks like behind you from every pixel you are not covering.
3. **Vanish**: MediaPipe Selfie Segmentation finds you in each frame, and those
   pixels are replaced with the background plate. The camera keeps running, so
   the room stays live.

### The teleport effect

Half a second, in four beats (reappearing plays it in reverse):

1. **Flicker**: you strobe while a blue-white energy aura builds around you.
2. **Squeeze**: you are pinched sideways into a thin glowing sliver.
3. **Beam**: a vertical streak of light flashes where you stood.
4. **Ripple**: the air shimmers in the empty spot, then settles.

Each teleport plays a sound effect timed to the flash. The sounds are
synthesized by the app (no audio files included). To use your own, pass WAV
files with `--sound-vanish` and `--sound-appear`, or mute with `--no-sound`.

> The sound plays on your speakers, so others in the meeting hear it only if
> your microphone picks it up. With headphones, only you hear it.

## Setup (Windows)

1. **Install Python 3.12** (3.9–3.12 work) from <https://www.python.org/downloads/>.
2. **Install OBS Studio** from <https://obsproject.com/>. You don't need to
   use OBS itself: installing it adds the *OBS Virtual Camera* driver that this
   app sends video to.
   - Open OBS once and click **Start Virtual Camera**, then **Stop** it and
     close OBS. This registers the driver. OBS must be **closed** while this
     app runs.
3. Get the code:
   ```powershell
   git clone https://github.com/Bendifallah-Rami/goku-instant-transmission.git
   cd goku-instant-transmission
   ```

## Run it

**Easiest:** double-click `run.bat`. The first run creates a virtual
environment and installs everything.

**Manually:**

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m goku
```

Then, in your meeting app, go to video settings and choose
**OBS Virtual Camera** as your camera.

### Getting the best result

1. Start the app and sit normally for a few seconds, moving a little. The HUD
   shows *background seen: NN%*.
2. For a perfect, ghost-free vanish, press **`b`**, step out of the frame
   within 3 seconds, and a clean background photo is taken. It is saved to
   `background.png` and reused on the next start, as long as the camera and
   room have not moved.
3. Use a steady camera and good lighting. If the camera moves, capture a new
   background.

## Controls

| Action | What it does |
|---|---|
| ✌️ two fingers on forehead (hold ~0.3 s) | Teleport out / back in |
| `space` | Toggle manually |
| `b` | Capture a clean background (3 s countdown, step out of frame) |
| `d` | Debug overlay: forehead target and fingertips |
| `q` / `Esc` | Quit |

The preview window shows status text and the charge bar; **these overlays are
never sent to the meeting.**

## Options

```
python -m goku --help

--camera N        webcam index if you have several (default 0)
--width/--height  capture size (default 1280x720)
--fps N           capture fps (default 30)
--no-mirror       don't flip the image
--hold N          frames to hold the gesture (default 8; higher = fewer accidents)
--cooldown S      seconds between teleports (default 1.5)
--radius R        forehead hit size in face widths (default 0.45)
--background F    clean background file ('' to disable)
--no-sound        mute the teleport sound
--sound-vanish F  your own WAV for vanishing
--sound-appear F  your own WAV for reappearing
--no-vcam         preview only, no virtual camera
--no-preview      no preview window (still sends to the virtual camera)
```

## Troubleshooting

- **"Virtual camera unavailable: OBS Virtual Camera device not found"**: install
  OBS, then start and stop its virtual camera once (see Setup).
- **"Could not open camera 0"**: another app (the meeting itself, OBS, the
  Camera app) is using the webcam. Close it, or try `--camera 1`. In the
  meeting, pick *OBS Virtual Camera*, not your real webcam.
- **Gesture doesn't fire**: press `d` to see the forehead circle. Keep ring and
  pinky folded, keep index and middle together, and face the camera. Try
  `--radius 0.6`.
- **A faint outline of you stays visible**: capture a clean background with `b`.
- **Laggy video**: try `--width 960 --height 540`.

## Development

```powershell
pip install -r requirements-dev.txt
python -m pytest
```

Project layout:

```
goku/
  __main__.py     command line interface
  app.py          main loop
  camera.py       webcam capture
  gesture.py      two-fingers-on-forehead detection
  state.py        debounce / cooldown / toggle logic
  segmentation.py person mask
  background.py   self-learning background plate
  effects.py      compositing and the teleport animation
  sound.py        synthesized teleport sounds
  hud.py          preview-only overlay
  output.py       virtual camera output
tests/            unit tests and a headless end-to-end test
```
