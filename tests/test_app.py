"""Runs the full App loop headless with a fake camera (no webcam needed)."""

import numpy as np

from goku import app as app_module
from goku.config import Config


class FakeCamera:
    def __init__(self, *args, **kwargs):
        self.width, self.height, self.fps = 320, 240, 30
        self.frames = 5

    def read(self):
        if self.frames == 0:
            return None
        self.frames -= 1
        return np.full((self.height, self.width, 3), 120, np.uint8)

    def release(self):
        pass


def test_app_runs_headless(monkeypatch, tmp_path):
    monkeypatch.setattr(app_module, "Camera", FakeCamera)
    cfg = Config(virtual_cam=False, preview=False, background_path=str(tmp_path / "bg.png"))
    app_module.App(cfg).run()  # must exit cleanly when the camera stops


class SignDetector:
    """Pretends to see the clone sign, then the teleport, then nothing."""

    def __init__(self, *args, **kwargs):
        self.n = 0
        self.debug = {}

    def detect(self, frame):
        from goku.gesture import Gestures

        self.n += 1
        if self.n <= 10:
            return Gestures(clone=True)
        if 15 <= self.n <= 25:
            return Gestures(teleport=True)
        return Gestures()

    def close(self):
        pass


class PersonSegmenter:
    def __init__(self, *args, **kwargs):
        pass

    def mask(self, frame, out_size=None):
        w, h = out_size
        m = np.zeros((h, w), np.float32)
        m[h // 4:, w // 3: 2 * w // 3] = 1.0
        return m

    def close(self):
        pass


def test_app_summons_clones_and_teleports(monkeypatch, tmp_path):
    class LongCamera(FakeCamera):
        def __init__(self, *a, **k):
            super().__init__()
            self.frames = 40

    monkeypatch.setattr(app_module, "Camera", LongCamera)
    monkeypatch.setattr(app_module, "GestureDetector", SignDetector)
    monkeypatch.setattr(app_module, "PersonSegmenter", PersonSegmenter)
    sent = []
    monkeypatch.setattr(app_module.VirtualCamera, "send", lambda self, f: sent.append(f))
    cfg = Config(virtual_cam=False, preview=False, sound=False, hold_frames=3, cooldown_s=0,
                 background_path=str(tmp_path / "bg.png"))
    app_module.App(cfg).run()
    assert len(sent) == 40
