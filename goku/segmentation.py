"""Person segmentation: which pixels belong to you."""

import cv2
import mediapipe as mp
import numpy as np


class PersonSegmenter:
    """Wraps MediaPipe Selfie Segmentation and returns a soft person mask."""

    def __init__(self, threshold=0.5, dilate_px=15):
        self._seg = mp.solutions.selfie_segmentation.SelfieSegmentation(
            model_selection=1  # landscape model: faster, good for webcams
        )
        self.threshold = threshold
        size = max(1, dilate_px) | 1  # odd kernel size
        self._kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))

    def mask(self, frame_bgr):
        """Return a float32 mask in [0, 1] where 1 means "person"."""
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        result = self._seg.process(rgb)
        raw = result.segmentation_mask
        if raw is None:
            return np.zeros(frame_bgr.shape[:2], np.float32)

        hard = (raw > self.threshold).astype(np.uint8)
        # Grow the mask so hair and edges do not leave a "ghost" outline.
        hard = cv2.dilate(hard, self._kernel)
        soft = cv2.GaussianBlur(hard.astype(np.float32), (21, 21), 0)
        return np.clip(soft, 0.0, 1.0)

    def close(self):
        self._seg.close()
