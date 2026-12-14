import numpy as np

from goku import gesture as g
from goku.clones import POP_AT, CloneEffect, clone_offsets


def two_finger_hand(base, tip, spread=10.0):
    """A hand making the two-finger sign, fingers pointing from base to tip."""
    bx, by = base
    tx, ty = tip
    dx, dy = tx - bx, ty - by
    n = np.hypot(dx, dy)
    ux, uy = dx / n, dy / n  # finger direction
    px, py = -uy * spread / 2, ux * spread / 2  # sideways, between the two fingers
    wrist = (bx - ux * 60, by - uy * 60)
    hand = [wrist] * 21
    for (mcp, pip, tipi), side in (((g.INDEX_MCP, g.INDEX_PIP, g.INDEX_TIP), -1),
                                   ((g.MIDDLE_MCP, g.MIDDLE_PIP, g.MIDDLE_TIP), 1)):
        hand[mcp] = (bx + side * px, by + side * py)
        hand[pip] = (bx + ux * n * 0.45 + side * px, by + uy * n * 0.45 + side * py)
        hand[tipi] = (tx + side * px, ty + side * py)
    for pip, tipi in ((g.RING_PIP, g.RING_TIP), (g.PINKY_PIP, g.PINKY_TIP)):
        hand[pip] = (bx + ux * 20, by + uy * 20)
        hand[tipi] = (bx - ux * 5, by - uy * 5)  # folded back toward the palm
    return hand


def test_crossed_hands_make_clone_sign():
    vertical = two_finger_hand((300, 300), (300, 200))  # pointing up
    horizontal = two_finger_hand((250, 250), (350, 250))  # pointing right, crossing it
    assert g.is_clone_sign(vertical, horizontal)


def test_parallel_hands_are_not_clone_sign():
    a = two_finger_hand((300, 300), (300, 200))
    b = two_finger_hand((320, 300), (320, 200))
    assert not g.is_clone_sign(a, b)


def test_hands_apart_are_not_clone_sign():
    a = two_finger_hand((100, 300), (100, 200))
    b = two_finger_hand((400, 250), (500, 250))
    assert not g.is_clone_sign(a, b)


def test_segment_distance():
    assert g.segment_distance((0, 0), (10, 0), (5, -5), (5, 5)) == 0.0
    assert g.segment_distance((0, 0), (10, 0), (0, 3), (10, 3)) == 3.0


def test_offsets_stay_in_frame():
    # Person near the right edge: clones should go to the left.
    offs = clone_offsets(cx=560, width=100, frame_w=640, count=2)
    assert len(offs) == 2
    assert all(0 < 560 + d < 640 for d in offs)
    # Centred: one on each side.
    offs = clone_offsets(cx=320, width=100, frame_w=640, count=2)
    assert sorted(np.sign(offs)) == [-1, 1]


def scene(h=120, w=320):
    frame = np.full((h, w, 3), 40, np.uint8)
    mask = np.zeros((h, w), np.float32)
    mask[30:110, 140:180] = 1.0
    frame[mask > 0] = (30, 60, 200)
    return frame, mask


def test_clones_pop_in_under_smoke_and_stay():
    frame, mask = scene()
    c = CloneEffect(count=2, smoke_s=1.0, seed=0)
    for _ in range(10):
        c.push(frame, mask)
    c.trigger(0.0, summon=True, mask=mask)
    assert not c.visible(POP_AT / 2)
    assert c.visible(POP_AT + 0.01)
    assert c.visible(5.0)  # after the smoke clears
    out = c.render(np.full_like(frame, 40), frame, mask, 5.0, person_on_top=True)
    # Clone colour shows up away from the real person.
    reds = np.argwhere((out[..., 2] > 150).any(axis=0)).ravel()
    assert reds.min() < 140 and reds.max() > 180


def test_dismiss_hides_clones():
    frame, mask = scene()
    c = CloneEffect(count=2, smoke_s=1.0, seed=0)
    c.push(frame, mask)
    c.trigger(0.0, summon=True, mask=mask)
    c.trigger(2.0, summon=False, mask=mask)
    assert c.visible(2.1)
    assert not c.visible(2.0 + POP_AT + 0.01)
    assert not c.active(5.0)


def test_dismiss_without_summon_is_safe():
    frame, mask = scene()
    c = CloneEffect(seed=0)
    c.trigger(0.0, summon=False, mask=mask)
    out = c.render(frame.copy(), frame, mask, 0.1, person_on_top=True)
    assert out.shape == frame.shape
