from goku.state import TeleportState


class FakeClock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def feed(state, seen, n):
    return [state.update(seen) for _ in range(n)]


def test_fires_only_after_hold():
    s = TeleportState(hold_frames=5, cooldown_s=0, clock=FakeClock())
    assert feed(s, True, 4) == [False] * 4
    assert s.update(True) is True
    assert s.invisible


def test_short_flicker_does_not_fire():
    s = TeleportState(hold_frames=5, cooldown_s=0, clock=FakeClock())
    feed(s, True, 3)
    s.update(False)
    assert not any(feed(s, True, 4))
    assert not s.invisible


def test_holding_does_not_toggle_back():
    s = TeleportState(hold_frames=3, cooldown_s=0, clock=FakeClock())
    feed(s, True, 3)
    assert s.invisible
    assert not any(feed(s, True, 50))
    assert s.invisible


def test_release_and_repeat_toggles_back():
    clock = FakeClock()
    s = TeleportState(hold_frames=3, cooldown_s=1.0, clock=clock)
    feed(s, True, 3)
    s.update(False)
    clock.t += 2.0
    feed(s, True, 3)
    assert not s.invisible


def test_cooldown_blocks_quick_retrigger():
    clock = FakeClock()
    s = TeleportState(hold_frames=2, cooldown_s=1.5, clock=clock)
    feed(s, True, 2)
    s.update(False)
    clock.t += 0.5
    assert not any(feed(s, True, 10))
    assert s.invisible


def test_progress():
    s = TeleportState(hold_frames=4, cooldown_s=0, clock=FakeClock())
    feed(s, True, 2)
    assert s.progress == 0.5
