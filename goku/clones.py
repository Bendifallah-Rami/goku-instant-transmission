"""Clones: copies of you that pop in (and out) in a puff of smoke.

Each clone is a replay of your live picture a few frames in the past, shifted
to the side. The delay makes every copy move like you but slightly out of
sync, which reads as separate people instead of a mirror trick. Clones are
drawn behind the real you, so you always stay in front.
"""

from collections import deque

import cv2
import numpy as np

from .effects import person_box

POP_AT = 0.3  # point in the smoke animation where clones appear/disappear


def clone_offsets(cx, width, frame_w, count, spacing=1.1):
    """Horizontal offsets for `count` clones, preferring spots inside the frame.

    Tries left/right alternately at growing distances and skips spots whose
    centre would fall outside the picture.
    """
    step = max(width * spacing, frame_w * 0.12)
    candidates = []
    for ring in range(1, count + 2):
        candidates += [-ring * step, ring * step]
    inside = [d for d in candidates if 0.08 * frame_w < cx + d < 0.92 * frame_w]
    chosen = inside[:count]
    for d in candidates:  # not enough room: accept partly-visible clones
        if len(chosen) >= count:
            break
        if d not in chosen:
            chosen.append(d)
    return chosen


def _shift(img, dx, border):
    h, w = img.shape[:2]
    m = np.float32([[1, 0, dx], [0, 1, 0]])
    return cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_NEAREST,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=border)


class SmokePuff:
    """A procedural cloud of smoke rendered at 1/4 resolution."""

    def __init__(self, seed=None):
        self.rng = np.random.default_rng(seed)
        self._texture = None

    def _noise(self, shape):
        """Multi-octave value noise, cached per frame size."""
        if self._texture is None or self._texture.shape != shape:
            h, w = shape
            tex = np.zeros(shape, np.float32)
            for cell, weight in ((24, 0.5), (10, 0.3), (4, 0.2)):
                grid = self.rng.random((h // cell + 2, w // cell + 2)).astype(np.float32)
                tex += weight * cv2.resize(grid, (w, h), interpolation=cv2.INTER_CUBIC)
            self._texture = np.clip(tex, 0, 1)
        return self._texture

    def blobs(self, cx, cy, radius):
        """Random sub-clouds that make up one puff (fixed for its lifetime)."""
        n = 9
        ang = self.rng.uniform(0, 2 * np.pi, n)
        rad = self.rng.uniform(0.1, 0.55, n) * radius
        return [(cx + np.cos(a) * r, cy + np.sin(a) * r * 1.3, radius * self.rng.uniform(0.35, 0.6))
                for a, r in zip(ang, rad)]

    def density(self, shape, puffs, p):
        """Smoke opacity (H/4 x W/4) for all puffs at animation progress p."""
        h, w = shape
        sh, sw = h // 4, w // 4
        ys, xs = np.mgrid[0:sh, 0:sw].astype(np.float32) * 4
        grow = 0.55 + 0.9 * p  # puffs billow outwards
        rise = 40 * p  # and drift upwards
        d = np.zeros((sh, sw), np.float32)
        for blobs in puffs:
            for bx, by, br in blobs:
                r = br * grow
                d += np.exp(-((xs - bx) ** 2 + (ys - by + rise) ** 2) / (2 * r * r))
        noise = self._noise((sh, sw))
        noise = np.roll(noise, -int(p * 12), axis=0)  # wisps rising
        # Thick quickly, then thins out from the edges.
        fade = min(1.0, p / 0.15) * (1 - p) ** 1.3
        return np.clip(d * (0.55 + 0.9 * noise) * 1.4 * fade, 0, 1), noise


class CloneEffect:
    def __init__(self, count=2, spacing=1.1, lag_frames=4, smoke_s=0.8, seed=None):
        self.count = count
        self.spacing = spacing
        self.lag_frames = lag_frames
        self.smoke_s = smoke_s
        self.summoned = False
        self.start = None
        self.offsets = []
        self.puffs = []
        self._anchor = None
        self.history = deque(maxlen=lag_frames * count + 1)
        self.smoke = SmokePuff(seed)

    def push(self, frame, mask):
        """Remember the latest frame so clones can replay it with a delay."""
        self.history.append((frame, mask))

    def trigger(self, now, summon, mask):
        """Start the smoke and make clones appear (summon) or vanish."""
        self.start = now
        self.summoned = summon
        if summon:
            box = person_box(mask)
            h, w = mask.shape
            if box is None:
                cx, cy, width = w / 2, h / 2, w * 0.25
            else:
                cx, cy, _, _, width = box
            self.offsets = clone_offsets(cx, width, w, self.count, self.spacing)
            self._anchor = (cx, cy, width)
        if self._anchor is None:
            self.puffs = []
            return
        cx, cy, width = self._anchor
        self.puffs = [self.smoke.blobs(cx + d, cy, max(width, 80) * 0.75) for d in self.offsets]

    def _progress(self, now):
        if self.start is None:
            return None
        p = (now - self.start) / self.smoke_s
        return p if p < 1 else None

    def visible(self, now):
        """Are clones on screen right now?"""
        p = self._progress(now)
        if p is None:
            return self.summoned
        return (p >= POP_AT) if self.summoned else (p < POP_AT)

    def active(self, now):
        return self.visible(now) or self._progress(now) is not None

    def render(self, out, frame, mask, now, person_on_top):
        """Draw clones (and smoke) onto `out`, then the real person if requested."""
        if self.visible(now) and self.history:
            for i, dx in enumerate(self.offsets):
                lag = min(len(self.history) - 1, self.lag_frames * (i + 1))
                old_frame, old_mask = self.history[-1 - lag]
                c_frame = _shift(old_frame, dx, (0, 0, 0))
                c_mask = _shift(old_mask, dx, 0)
                out = cv2.blendLinear(c_frame, out, c_mask, 1.0 - c_mask)
            if person_on_top:
                out = cv2.blendLinear(frame, out, mask, 1.0 - mask)

        p = self._progress(now)
        if p is not None and self.puffs:
            h, w = out.shape[:2]
            dens, noise = self.smoke.density((h, w), self.puffs, p)
            shade = (205 + 50 * noise)[..., None]  # light grey with soft shading
            color = np.clip(np.repeat(shade, 3, axis=2), 0, 255).astype(np.uint8)
            color = cv2.resize(color, (w, h))
            a = cv2.resize(dens, (w, h))
            out = cv2.blendLinear(color, out, a, 1.0 - a)
        return out
