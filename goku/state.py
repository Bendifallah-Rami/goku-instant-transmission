"""Turns a noisy per-frame gesture signal into clean visible/invisible toggles."""

import time


class TeleportState:
    """Toggles visibility when the gesture is held, with debounce and cooldown.

    * The gesture must be seen for `hold_frames` frames in a row to fire.
    * After firing, the hand must leave the pose before it can fire again,
      so keeping your fingers on your forehead does not flicker in and out.
    * A cooldown blocks accidental double toggles.
    """

    def __init__(self, hold_frames=8, cooldown_s=1.5, clock=time.monotonic):
        self.hold_frames = hold_frames
        self.cooldown_s = cooldown_s
        self.clock = clock
        self.invisible = False
        self._streak = 0
        self._armed = True
        self._last_toggle = -1e9

    @property
    def on(self):
        """Generic name for the toggled state (used for clones)."""
        return self.invisible

    @property
    def progress(self):
        """How close the current hold is to firing, from 0 to 1."""
        return min(1.0, self._streak / self.hold_frames) if self._armed else 0.0

    def toggle(self):
        self.invisible = not self.invisible
        self._last_toggle = self.clock()
        return self.invisible

    def update(self, gesture_seen):
        """Feed one frame's detection. Returns True if visibility just toggled."""
        if not gesture_seen:
            self._streak = 0
            self._armed = True
            return False

        if not self._armed or self.clock() - self._last_toggle < self.cooldown_s:
            return False

        self._streak += 1
        if self._streak >= self.hold_frames:
            self._streak = 0
            self._armed = False
            self.toggle()
            return True
        return False
