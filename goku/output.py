"""Sends processed frames to a virtual webcam that Zoom/Meet/Teams can select."""

import cv2


class VirtualCamera:
    """Thin wrapper over pyvirtualcam; disabled gracefully if unavailable."""

    def __init__(self, width, height, fps, enabled=True):
        self.cam = None
        self.error = None
        if not enabled:
            return
        try:
            import pyvirtualcam

            self.cam = pyvirtualcam.Camera(
                width=width, height=height, fps=fps,
                fmt=pyvirtualcam.PixelFormat.BGR,
            )
        except Exception as exc:  # backend missing, already in use, ...
            self.error = str(exc)

    @property
    def device(self):
        return self.cam.device if self.cam else None

    def send(self, frame_bgr):
        if self.cam is None:
            return
        if frame_bgr.shape[1] != self.cam.width or frame_bgr.shape[0] != self.cam.height:
            frame_bgr = cv2.resize(frame_bgr, (self.cam.width, self.cam.height))
        self.cam.send(frame_bgr)

    def close(self):
        if self.cam is not None:
            self.cam.close()
            self.cam = None
