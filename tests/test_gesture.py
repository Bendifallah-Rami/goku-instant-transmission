from goku import gesture as g

FACE_WIDTH = 200.0
FOREHEAD = (320.0, 150.0)


def make_hand(index_ext=True, middle_ext=True, ring_ext=False, pinky_ext=False,
              tip_at=(320.0, 150.0), spread=12.0):
    """Build a 21-point hand pointing up with the wrist below the fingertips."""
    tx, ty = tip_at
    wrist = (tx, ty + 180)
    hand = [wrist] * 21

    def finger(pip_i, tip_i, x, extended):
        pip = (x, ty + 90)
        tip = (x, ty) if extended else (x, ty + 150)  # folded tip sits near the palm
        hand[pip_i] = pip
        hand[tip_i] = tip

    finger(g.INDEX_PIP, g.INDEX_TIP, tx - spread / 2, index_ext)
    finger(g.MIDDLE_PIP, g.MIDDLE_TIP, tx + spread / 2, middle_ext)
    finger(g.RING_PIP, g.RING_TIP, tx + 20, ring_ext)
    finger(g.PINKY_PIP, g.PINKY_TIP, tx + 35, pinky_ext)
    return hand


def test_two_fingers_on_forehead_detected():
    assert g.is_instant_transmission(make_hand(), FOREHEAD, FACE_WIDTH)


def test_hand_far_from_forehead_rejected():
    hand = make_hand(tip_at=(600.0, 400.0))
    assert not g.is_instant_transmission(hand, FOREHEAD, FACE_WIDTH)


def test_open_hand_rejected():
    hand = make_hand(ring_ext=True, pinky_ext=True)
    assert not g.is_instant_transmission(hand, FOREHEAD, FACE_WIDTH)


def test_single_finger_rejected():
    hand = make_hand(middle_ext=False)
    assert not g.is_instant_transmission(hand, FOREHEAD, FACE_WIDTH)


def test_peace_sign_v_rejected():
    hand = make_hand(spread=200.0)
    assert not g.is_two_finger_sign(hand)


def test_radius_scales_with_face_width():
    hand = make_hand(tip_at=(320.0, 220.0))  # 70 px below the forehead point
    assert not g.fingers_on_forehead(hand, FOREHEAD, FACE_WIDTH, radius=0.3)
    assert g.fingers_on_forehead(hand, FOREHEAD, FACE_WIDTH, radius=0.4)
