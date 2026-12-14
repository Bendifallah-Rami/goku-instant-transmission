"""Compositing and the teleport animation."""

import math

import cv2
import numpy as np


def composite(frame, plate, person_mask, person_alpha):
    """Blend the person over the background plate.

    person_alpha = 1 shows you normally, 0 removes you completely.
    """
    if person_alpha >= 1.0:
        return frame
    a = person_mask * np.float32(person_alpha)
    return cv2.blendLinear(frame, plate, a, 1.0 - a)


def _glitch_rows(img, strength, rng, band=12):
    """Shift horizontal bands of the image left/right for a glitchy look."""
    if strength <= 0:
        return img
    out = img.copy()
    max_shift = int(40 * strength)
    for y in range(0, img.shape[0], band):
        if rng.random() < 0.5:
            out[y:y + band] = np.roll(img[y:y + band], rng.integers(-max_shift, max_shift + 1), axis=1)
    return out


class TeleportEffect:
    """A short Instant-Transmission style flicker, glitch and flash."""

    def __init__(self, duration_s=0.6, seed=None):
        self.duration_s = duration_s
        self.start = None
        self.vanishing = True
        self.rng = np.random.default_rng(seed)

    def trigger(self, now, vanishing):
        self.start = now
        self.vanishing = vanishing

    def active(self, now):
        return self.start is not None and now - self.start < self.duration_s

    def person_alpha(self, now):
        """Visibility of the person at time `now` (with flicker)."""
        if self.start is None:
            return None
        t = min(1.0, (now - self.start) / self.duration_s)
        base = 1.0 - t if self.vanishing else t
        # Strobe: blink faster as the animation goes on.
        flicker = 1.0 if math.sin(t * t * 60.0) > 0 else 0.25
        return float(np.clip(base * flicker if 0 < t < 1 else base, 0.0, 1.0))

    def render(self, frame, plate, person_mask, now, invisible):
        """Return the output frame, animated if an effect is running."""
        if not self.active(now):
            return composite(frame, plate, person_mask, 0.0 if invisible else 1.0)

        t = (now - self.start) / self.duration_s
        intensity = math.sin(math.pi * t)  # 0 -> 1 -> 0
        person = _glitch_rows(frame, intensity, self.rng)
        mask = _glitch_rows(person_mask, intensity, self.rng)
        out = composite(person, plate, mask, self.person_alpha(now)).astype(np.float32)

        # Energy glow around your silhouette (computed at 1/4 size for speed).
        h, w = mask.shape
        small = cv2.resize(mask, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
        edge = cv2.GaussianBlur(small, (9, 9), 0) - cv2.erode(small, np.ones((3, 3), np.uint8))
        edge = cv2.resize(np.clip(edge, 0, 1) * intensity, (w, h))
        glow = np.array([255, 230, 120], np.float32)  # BGR: light cyan / blue
        out += edge[..., None] * glow

        # Quick white flash at the peak of the jump.
        out += 90.0 * max(0.0, intensity - 0.6) / 0.4
        return np.clip(out, 0, 255).astype(np.uint8)
