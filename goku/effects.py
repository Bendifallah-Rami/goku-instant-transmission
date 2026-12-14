"""Compositing and the Instant Transmission animation.

Vanish timeline (u goes 0 -> 1; reappearing plays the same timeline backwards
on the live picture):

    0.00 - 0.30  flicker: you strobe while a blue-white ki aura builds up
    0.30 - 0.65  squeeze: you are pinched sideways into a thin glowing sliver
    0.55 - 0.78  beam:    a vertical streak of light flashes where you stood
    0.60 - 1.00  ripple:  the air shimmers where you were, then settles
"""

import math

import cv2
import numpy as np

AURA = np.array([255, 215, 120], np.float32)  # BGR light blue
CORE = np.array([255, 250, 235], np.float32)  # BGR near-white

FLICKER_END = 0.30
SQUEEZE_START, SQUEEZE_END = 0.30, 0.65
BEAM_START, BEAM_END = 0.55, 0.78
RIPPLE_START = 0.60


def composite(frame, plate, person_mask, person_alpha):
    """Blend the person over the background plate.

    person_alpha = 1 shows you normally, 0 removes you completely.
    """
    if person_alpha >= 1.0:
        return frame
    a = person_mask * np.float32(person_alpha)
    return cv2.blendLinear(frame, plate, a, 1.0 - a)


def _phase(u, start, end):
    """Position of u inside [start, end], clamped to 0..1."""
    return min(1.0, max(0.0, (u - start) / (end - start)))


def _bell(p):
    """0 -> 1 -> 0 over p in 0..1."""
    return math.sin(math.pi * p) if 0.0 < p < 1.0 else 0.0


def person_alpha_at(u):
    """How visible the (possibly squeezed) person is at timeline position u."""
    if u < FLICKER_END:
        # Three quick blinks that get deeper as the jump approaches.
        blink = math.sin(u / FLICKER_END * math.pi * 6) < 0
        return 0.55 - 0.3 * u / FLICKER_END if blink else 1.0
    if u < SQUEEZE_END:
        return 1.0
    return 0.0


def squeeze_at(u):
    """Horizontal scale of the person (1 = normal, ~0 = a thin sliver)."""
    p = _phase(u, SQUEEZE_START, SQUEEZE_END)
    return max(0.02, 1.0 - p ** 2.2)  # ease-in: slow start, snaps shut


def person_box(mask):
    """Centre x, centre y, top and bottom of the person, or None if absent."""
    small = mask[::4, ::4]
    ys, xs = np.nonzero(small > 0.5)
    if len(xs) < 20:
        return None
    return (float(xs.mean()) * 4, float(ys.mean()) * 4,
            float(np.percentile(ys, 2)) * 4, float(np.percentile(ys, 98)) * 4,
            float(np.percentile(xs, 98) - np.percentile(xs, 2)) * 4)


class TeleportEffect:
    """Instant Transmission: flicker, squeeze into a beam, flash, ripple."""

    def __init__(self, duration_s=0.5, seed=None):
        self.duration_s = duration_s
        self.start = None
        self.vanishing = True
        self.box = None
        self._grid = None

    def trigger(self, now, vanishing):
        self.start = now
        self.vanishing = vanishing
        self.box = None  # measured on the first animated frame

    def active(self, now):
        return self.start is not None and now - self.start < self.duration_s

    def _u(self, now):
        t = min(1.0, max(0.0, (now - self.start) / self.duration_s))
        return t if self.vanishing else 1.0 - t

    def person_alpha(self, now):
        """Visibility of the person at time `now` (None before any trigger)."""
        if self.start is None:
            return None
        return person_alpha_at(self._u(now))

    # -- layers ------------------------------------------------------------

    def _squeeze(self, img, s, cx, cy, stretch, border):
        m = np.float32([[s, 0, cx * (1 - s)], [0, stretch, cy * (1 - stretch)]])
        h, w = img.shape[:2]
        return cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=border)

    def _glow(self, mask, strength):
        """Soft aura plus a bright rim around the silhouette, as a uint8 image."""
        h, w = mask.shape
        small = cv2.resize(mask, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
        aura = np.clip(cv2.GaussianBlur(small, (0, 0), 5) * 1.5, 0, 1) - small * 0.7
        rim = np.clip(cv2.dilate(small, np.ones((3, 3), np.uint8)) - small, 0, 1)
        rim = cv2.GaussianBlur(rim, (0, 0), 0.8)
        light = (np.clip(aura, 0, 1)[..., None] * AURA * 0.45 + rim[..., None] * CORE * 0.9) * strength
        return cv2.resize(np.clip(light, 0, 255).astype(np.uint8), (w, h))

    def _beam(self, shape, strength):
        """A thin vertical streak of light with a bright centre flash."""
        h, w = shape
        cx, cy, top, bottom, width = self.box
        sh, sw = h // 4, w // 4
        xs = (np.arange(sw, dtype=np.float32) * 4 - cx)
        ys = (np.arange(sh, dtype=np.float32) * 4)
        half = max(bottom - top, 40) / 2 * (1 + 0.4 * strength)
        col = np.exp(-(xs / (6 + 10 * strength)) ** 2)
        row = np.exp(-((ys - cy) / half) ** 6)
        streak = np.outer(row, col)
        flash = np.exp(-((xs[None, :]) ** 2 + (ys[:, None] - cy) ** 2) / (2 * (0.35 * width + 1) ** 2))
        light = np.clip((streak + 0.5 * flash) * strength, 0, 1)[..., None] * CORE
        return cv2.resize(light.astype(np.uint8), (w, h))

    def _ripple(self, img, p):
        """Heat-shimmer rings spreading from where you stood."""
        h, w = img.shape[:2]
        cx, cy, top, bottom, width = self.box
        if self._grid is None or self._grid[0].shape != (h // 4, w // 4):
            gx, gy = np.meshgrid(np.arange(w // 4, dtype=np.float32) * 4,
                                 np.arange(h // 4, dtype=np.float32) * 4)
            self._grid = (gx, gy)
        gx, gy = self._grid
        dx, dy = gx - cx, (gy - cy) * 0.7
        r = np.sqrt(dx * dx + dy * dy) + 1e-3
        radius = max(width, 120) * (0.5 + 1.2 * p)
        amp = 9.0 * (1 - p) ** 2
        wave = np.sin(r / 9.0 - p * 25.0) * np.exp(-((r - radius) / (0.35 * radius)) ** 2) * amp
        map_x = cv2.resize(gx + wave * dx / r, (w, h))
        map_y = cv2.resize(gy + wave * dy / r, (w, h))
        return cv2.remap(img, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    # -- main --------------------------------------------------------------

    def render(self, frame, plate, person_mask, now, invisible):
        """Return the output frame, animated if an effect is running."""
        if not self.active(now):
            return composite(frame, plate, person_mask, 0.0 if invisible else 1.0)

        if self.box is None:
            self.box = person_box(person_mask)
        if self.box is None:  # nobody in frame: just cut
            return composite(frame, plate, person_mask, 0.0 if invisible else 1.0)

        u = self._u(now)
        cx, cy, top, bottom, width = self.box
        empty = composite(frame, plate, person_mask, 0.0)  # live room without you

        # Shimmer the room once you are gone.
        if u > RIPPLE_START:
            empty = self._ripple(empty, _phase(u, RIPPLE_START, 1.0))
        out = empty

        alpha = person_alpha_at(u)
        energy = min(1.0, u / FLICKER_END)  # aura builds during the flicker
        if alpha > 0:
            s = squeeze_at(u)
            sq = _phase(u, SQUEEZE_START, SQUEEZE_END)
            person, mask = frame, person_mask
            if s < 1.0:
                stretch = 1.0 + 0.12 * sq
                person = self._squeeze(frame, s, cx, cy, stretch, (0, 0, 0))
                mask = self._squeeze(person_mask, s, cx, cy, stretch, 0)
            # Turn into pure energy as you are squeezed into the beam.
            whiten = 0.08 * energy + 0.85 * sq ** 1.5
            if whiten > 0:
                white = np.full_like(person, CORE.astype(np.uint8))
                person = cv2.addWeighted(person, 1 - whiten, white, whiten, 0)
            a = mask * np.float32(alpha)
            out = cv2.blendLinear(person, out, a, 1 - a)
            out = cv2.add(out, self._glow(mask, energy * (0.5 + 0.5 * sq)))

        beam = _bell(_phase(u, BEAM_START, BEAM_END))
        if beam > 0:
            out = cv2.add(out, self._beam(frame.shape[:2], beam))
        return out
