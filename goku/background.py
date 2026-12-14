"""Background plate: a picture of your room without you in it.

The plate learns continuously from every pixel you are *not* covering, so by
the time you teleport it usually knows most of the room. Areas it has never
seen (e.g. the wall right behind your head) are filled with inpainting. For a
perfect result, capture a clean plate once with the 'b' key while you are out
of frame.
"""

import os

import cv2
import numpy as np


class BackgroundModel:
    def __init__(self, learn_rate=0.08):
        self.learn_rate = learn_rate
        self.plate = None  # float32 HxWx3
        self.known = None  # float32 HxW, 1 = pixel has been seen

    def _ensure(self, frame):
        if self.plate is None or self.plate.shape[:2] != frame.shape[:2]:
            self.plate = frame.astype(np.float32)
            self.known = np.zeros(frame.shape[:2], np.float32)

    def update(self, frame, person_mask):
        """Learn from pixels where nobody is standing."""
        self._ensure(frame)
        visible = (person_mask < 0.1).astype(np.uint8)
        # Pixels seen for the first time are copied straight in.
        fresh = visible & (self.known < 0.5)
        np.copyto(self.plate, frame, where=fresh.astype(bool)[..., None], casting="unsafe")
        cv2.accumulateWeighted(frame, self.plate, self.learn_rate, mask=visible)
        cv2.max(self.known, visible.astype(np.float32), dst=self.known)

    def capture(self, frame):
        """Take the whole frame as a clean plate (you must be out of frame)."""
        self.plate = frame.astype(np.float32)
        self.known = np.ones(frame.shape[:2], np.float32)

    def coverage(self):
        """Fraction of the frame the plate has already seen (0..1)."""
        return 0.0 if self.known is None else float(self.known.mean())

    def filled_plate(self):
        """Return the plate as uint8 with never-seen areas inpainted."""
        plate = np.clip(self.plate, 0, 255).astype(np.uint8)
        holes = (self.known < 0.5).astype(np.uint8) * 255
        if not holes.any():
            return plate
        # Inpaint at quarter resolution: much faster and smooth enough.
        h, w = plate.shape[:2]
        small = cv2.resize(plate, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
        small_holes = cv2.resize(holes, (w // 4, h // 4), interpolation=cv2.INTER_NEAREST)
        small = cv2.inpaint(small, small_holes, 5, cv2.INPAINT_TELEA)
        big = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
        out = plate.copy()
        out[holes > 0] = big[holes > 0]
        return out

    def save(self, path):
        if self.plate is not None:
            cv2.imwrite(path, np.clip(self.plate, 0, 255).astype(np.uint8))

    def load(self, path, shape):
        """Load a saved clean plate if it matches the camera size."""
        if not os.path.exists(path):
            return False
        img = cv2.imread(path)
        if img is None:
            return False
        if img.shape[:2] != shape[:2]:
            img = cv2.resize(img, (shape[1], shape[0]))
        self.capture(img)
        return True
