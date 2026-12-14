"""Main loop: camera -> gesture + segmentation -> composite -> virtual camera."""

import time

import cv2

from .background import BackgroundModel
from .camera import Camera
from .effects import TeleportEffect
from .gesture import GestureDetector
from .output import VirtualCamera
from .segmentation import PersonSegmenter
from .state import TeleportState

DETECT_WIDTH = 640  # run hand/face models on a smaller frame for speed


class App:
    def __init__(self, config):
        self.cfg = config

    def run(self):
        cfg = self.cfg
        camera = Camera(cfg.camera_index, cfg.width, cfg.height, cfg.fps, cfg.mirror)
        segmenter = PersonSegmenter(cfg.mask_threshold)
        detector = GestureDetector(cfg.forehead_radius)
        background = BackgroundModel(cfg.background_learn_rate)
        state = TeleportState(cfg.hold_frames, cfg.cooldown_s)
        effect = TeleportEffect(cfg.effect_duration_s)
        vcam = VirtualCamera(camera.width, camera.height, int(round(camera.fps)), cfg.virtual_cam)

        print(f"Camera: {camera.width}x{camera.height} @ {camera.fps:.0f} fps")
        if vcam.device:
            print(f"Virtual camera: {vcam.device}  <- select it in Zoom/Meet/Teams")
        elif cfg.virtual_cam:
            print(f"Virtual camera unavailable: {vcam.error}")

        try:
            while True:
                frame = camera.read()
                if frame is None:
                    print("Camera stopped sending frames.")
                    break
                now = time.monotonic()

                small = cv2.resize(frame, (DETECT_WIDTH, int(frame.shape[0] * DETECT_WIDTH / frame.shape[1])))
                if state.update(detector.detect(small)):
                    effect.trigger(now, vanishing=state.invisible)
                    print("Instant Transmission!", "Gone." if state.invisible else "Back.")

                mask = segmenter.mask(frame)
                background.update(frame, mask)

                if state.invisible or effect.active(now):
                    out = effect.render(frame, background.filled_plate(), mask, now, state.invisible)
                else:
                    out = frame

                vcam.send(out)
                if cfg.preview:
                    cv2.imshow("Goku Instant Transmission", out)
                    if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                        break
        except KeyboardInterrupt:
            pass
        finally:
            vcam.close()
            detector.close()
            segmenter.close()
            camera.release()
            cv2.destroyAllWindows()
