import wave

import cv2
import numpy as np

from goku import effects as fx
from goku.sound import RATE, synth_teleport, write_wav


def scene(h=120, w=160):
    plate = np.full((h, w, 3), 40, np.uint8)
    mask = np.zeros((h, w), np.float32)
    cv2.circle(mask, (80, 70), 30, 1, -1)
    frame = plate.copy()
    frame[mask > 0.5] = (30, 60, 200)
    return frame, plate, mask


def test_squeeze_shrinks_to_a_sliver():
    assert fx.squeeze_at(0.0) == 1.0
    assert fx.squeeze_at(fx.SQUEEZE_END) < 0.05


def test_vanish_ends_on_empty_room_and_appear_ends_on_person():
    frame, plate, mask = scene()
    e = fx.TeleportEffect(duration_s=0.5)
    e.trigger(0.0, vanishing=True)
    gone = e.render(frame, plate, mask, 0.499, invisible=True)
    assert np.abs(gone.astype(int) - plate).mean() < 3  # only a faint ripple left

    e.trigger(1.0, vanishing=False)
    back = e.render(frame, plate, mask, 1.499, invisible=False)
    assert np.abs(back.astype(int) - frame).mean() < 3


def test_beam_brightens_where_you_stood():
    frame, plate, mask = scene()
    e = fx.TeleportEffect(duration_s=1.0)
    e.trigger(0.0, vanishing=True)
    peak = (fx.BEAM_START + fx.BEAM_END) / 2
    out = e.render(frame, plate, mask, peak, invisible=True)
    assert out[:, 75:85].mean() > out[:, :20].mean() + 30


def test_empty_frame_just_cuts():
    frame, plate, mask = scene()
    e = fx.TeleportEffect(duration_s=0.5)
    e.trigger(0.0, vanishing=True)
    out = e.render(frame, plate, np.zeros_like(mask), 0.2, invisible=True)
    assert out.shape == frame.shape


def test_sounds_are_normalized_and_saved(tmp_path):
    for vanish in (True, False):
        s = synth_teleport(vanish)
        assert 0.5 < np.abs(s).max() <= 0.86
        path = tmp_path / f"{vanish}.wav"
        write_wav(str(path), s)
        with wave.open(str(path)) as w:
            assert w.getframerate() == RATE and w.getnframes() == len(s)
