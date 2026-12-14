"""Person segmentation: which pixels belong to you."""

import cv2
import mediapipe as mp
import numpy as np


class PersonSegmenter:
    """Wraps MediaPipe Selfie Segmentation and returns a soft person mask."""

    def __init__(self, threshold=0.5, dilate_px=9):
        self._seg = mp.solutions.selfie_segmentation.SelfieSegmentation(
            model_selection=1  # landscape model: faster, good for webcams
        )
        self.threshold = threshold
        size = max(1, dilate_px) | 1  # odd kernel size
        self._kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))

    def mask(self, frame_bgr, out_size=None):
        """Return a float32 mask in [0, 1] where 1 means "person".

        Pass a small frame and `out_size=(w, h)` to run the model and the
        clean-up at low resolution and upscale only the final mask.
        """
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        result = self._seg.process(rgb)
        raw = result.segmentation_mask
        h, w = frame_bgr.shape[:2]
        if out_size is None:
            out_size = (w, h)
        if raw is None:
            return np.zeros((out_size[1], out_size[0]), np.float32)

        hard = (raw > self.threshold).astype(np.uint8)
        # Grow the mask so hair and edges do not leave a "ghost" outline.
        hard = cv2.dilate(hard, self._kernel)
        soft = cv2.GaussianBlur(hard.astype(np.float32), (11, 11), 0)
        if (w, h) != tuple(out_size):
            soft = cv2.resize(soft, out_size, interpolation=cv2.INTER_LINEAR)
        return np.clip(soft, 0.0, 1.0)

    def close(self):
        self._seg.close()
