import numpy as np

from goku.background import BackgroundModel
from goku.effects import TeleportEffect, composite


def test_composite_removes_person():
    frame = np.full((4, 4, 3), 200, np.uint8)
    plate = np.zeros((4, 4, 3), np.uint8)
    mask = np.ones((4, 4), np.float32)
    assert composite(frame, plate, mask, 0.0).max() == 0
    assert composite(frame, plate, mask, 1.0).min() == 200


def test_effect_ends_fully_invisible():
    e = TeleportEffect(duration_s=0.5, seed=0)
    e.trigger(10.0, vanishing=True)
    assert e.active(10.2)
    assert not e.active(10.6)
    assert e.person_alpha(10.5) == 0.0


def test_background_learns_uncovered_pixels():
    bg = BackgroundModel()
    frame = np.full((8, 8, 3), 50, np.uint8)
    mask = np.zeros((8, 8), np.float32)
    mask[:, :4] = 1.0  # person covers the left half
    bg.update(frame, mask)
    assert bg.coverage() == 0.5
    filled = bg.filled_plate()
    assert filled.shape == frame.shape
