"""Main loop: camera -> gesture + segmentation -> composite -> virtual camera."""

import time

import cv2

from .background import BackgroundModel
from .camera import Camera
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
        return True

    def run(self):
        cfg = self.cfg
        camera = Camera(cfg.camera_index, cfg.width, cfg.height, cfg.fps, cfg.mirror)
        segmenter = PersonSegmenter(cfg.mask_threshold)
        detector = GestureDetector(cfg.forehead_radius)
        background = BackgroundModel(cfg.background_learn_rate)
        state = TeleportState(cfg.hold_frames, cfg.cooldown_s)
        effect = TeleportEffect(cfg.effect_duration_s)
        sound = SoundPlayer(cfg.sound, cfg.sound_vanish or None, cfg.sound_appear or None)
        vcam = VirtualCamera(camera.width, camera.height, int(round(camera.fps)), cfg.virtual_cam)

        print(f"Camera: {camera.width}x{camera.height} @ {camera.fps:.0f} fps")
        if cfg.background_path and background.load(cfg.background_path, (camera.height, camera.width)):
            print(f"Loaded saved background from {cfg.background_path}")
        if vcam.device:
            print(f"Virtual camera: {vcam.device}  <- select it in Zoom/Meet/Teams")
        elif cfg.virtual_cam:
            print(f"Virtual camera unavailable: {vcam.error}")
        print("Put two fingers on your forehead to teleport. Press q in the preview to quit.")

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

                if state.invisible or effect.active(now):
                    out = effect.render(frame, background.filled_plate(), mask, now, state.invisible)
                else:
                    out = frame

                vcam.send(out)
                if cfg.preview:
                    view = draw_hud(out, state.invisible, state.progress, background.coverage(),
                                    self._fps, vcam.device is not None, message)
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
