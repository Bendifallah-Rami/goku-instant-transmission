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
