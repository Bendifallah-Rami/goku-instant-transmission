"""Main loop: camera -> gesture + segmentation -> composite -> virtual camera."""

import time

import cv2

from .background import BackgroundModel
from .camera import Camera
from .clones import CloneEffect
from .effects import TeleportEffect
from .gesture import GestureDetector
from .hud import draw_debug, draw_hud
from .output import VirtualCamera
from .segmentation import PersonSegmenter
from .sound import SoundPlayer
from .state import TeleportState

DETECT_WIDTH = 640  # run hand/face models on a smaller frame for speed
WINDOW = "Goku Instant Transmission"
CAPTURE_COUNTDOWN_S = 3.0


class App:
    def __init__(self, config):
        self.cfg = config
        self.show_debug = False
        self.capture_at = None  # time at which to grab a clean background plate
        self._clone_key = False  # 'c' pressed; handled once the mask is ready
        self._fps = 0.0
        self._last_t = None

    def _tick_fps(self, now):
        if self._last_t is not None:
            dt = now - self._last_t
            if dt > 0:
                self._fps = 0.9 * self._fps + 0.1 * (1.0 / dt)
        self._last_t = now

    @staticmethod
    def _teleport(now, state, effect, sound):
        effect.trigger(now, vanishing=state.invisible)
        sound.play(vanish=state.invisible)

    def _toggle_clones(self, now, clone_state, clones, mask, sound, by_gesture=False):
        if not by_gesture:
            clone_state.toggle()
        clones.trigger(now, summon=clone_state.on, mask=mask)
        sound.poof()
        print("Clones!", "Summoned." if clone_state.on else "Dismissed.")

    def _handle_key(self, key, now, state, effect, sound):
        """Return False to quit."""
        if key in (ord("q"), 27):
            return False
        if key == ord(" "):
            state.toggle()
            self._teleport(now, state, effect, sound)
        elif key == ord("d"):
            self.show_debug = not self.show_debug
        elif key == ord("b"):
            self.capture_at = now + CAPTURE_COUNTDOWN_S
        elif key == ord("c") and self.cfg.clone_count > 0:
            self._clone_key = True
        return True

    def run(self):
        cfg = self.cfg
        camera = Camera(cfg.camera_index, cfg.width, cfg.height, cfg.fps, cfg.mirror)
        segmenter = PersonSegmenter(cfg.mask_threshold)
        detector = GestureDetector(cfg.forehead_radius)
        background = BackgroundModel(cfg.background_learn_rate)
        state = TeleportState(cfg.hold_frames, cfg.cooldown_s)
        effect = TeleportEffect(cfg.effect_duration_s)
        clone_state = TeleportState(cfg.hold_frames, cfg.cooldown_s)
        clones = CloneEffect(max(1, cfg.clone_count), cfg.clone_spacing, cfg.clone_lag_frames)
        sound = SoundPlayer(cfg.sound, cfg.sound_vanish or None, cfg.sound_appear or None,
                            cfg.sound_poof or None)
        vcam = VirtualCamera(camera.width, camera.height, int(round(camera.fps)), cfg.virtual_cam)

        print(f"Camera: {camera.width}x{camera.height} @ {camera.fps:.0f} fps")
        if cfg.background_path and background.load(cfg.background_path, (camera.height, camera.width)):
            print(f"Loaded saved background from {cfg.background_path}")
        if vcam.device:
            print(f"Virtual camera: {vcam.device}  <- select it in Zoom/Meet/Teams")
        elif cfg.virtual_cam:
            print(f"Virtual camera unavailable: {vcam.error}")
        print("Put two fingers on your forehead to teleport.")
        if cfg.clone_count:
            print(f"Cross two fingers of each hand in a '+' to summon {cfg.clone_count} clones.")
        print("Press q in the preview to quit.")

        try:
            while True:
                frame = camera.read()
                if frame is None:
                    print("Camera stopped sending frames.")
                    break
                now = time.monotonic()
                self._tick_fps(now)

                small = cv2.resize(frame, (DETECT_WIDTH, int(frame.shape[0] * DETECT_WIDTH / frame.shape[1])))
                gestures = detector.detect(small)
                if state.update(gestures.teleport):
                    self._teleport(now, state, effect, sound)
                    print("Instant Transmission!", "Gone." if state.invisible else "Back.")

                mask = segmenter.mask(small, (frame.shape[1], frame.shape[0]))
                message = None
                if self.capture_at is not None:
                    remaining = self.capture_at - now
                    if remaining <= 0:
                        background.capture(frame)
                        self.capture_at = None
                        if cfg.background_path:
                            background.save(cfg.background_path)
                        print("Clean background captured and saved.")
                    else:
                        message = f"Step out of frame... {remaining:.0f}"
                else:
                    background.update(frame, mask)

                if cfg.clone_count:
                    clones.push(frame, mask)
                    if clone_state.update(gestures.clone):
                        self._toggle_clones(now, clone_state, clones, mask, sound, by_gesture=True)
                    elif self._clone_key:
                        self._toggle_clones(now, clone_state, clones, mask, sound)
                self._clone_key = False

                teleporting = effect.active(now)
                if state.invisible or teleporting:
                    out = effect.render(frame, background.filled_plate(), mask, now, state.invisible)
                else:
                    out = frame
                if cfg.clone_count and clones.active(now):
                    person_on_top = not state.invisible and not teleporting
                    out = clones.render(out, frame, mask, now, person_on_top)

                vcam.send(out)
                if cfg.preview:
                    view = draw_hud(out, state.invisible, state.progress, background.coverage(),
                                    self._fps, vcam.device is not None, message,
                                    clones_on=clone_state.on and cfg.clone_count > 0,
                                    clone_count=cfg.clone_count,
                                    clone_progress=clone_state.progress if cfg.clone_count else 0.0)
                    if self.show_debug:
                        draw_debug(view, detector.debug)
                    cv2.imshow(WINDOW, view)
                    if not self._handle_key(cv2.waitKey(1) & 0xFF, now, state, effect, sound):
                        break
                    if cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                        break  # window closed with the X button
        except KeyboardInterrupt:
            pass
        finally:
            vcam.close()
            detector.close()
            segmenter.close()
            camera.release()
            cv2.destroyAllWindows()
