"""Detects Goku's Instant Transmission pose: index + middle finger on forehead.

The geometry helpers work on plain (x, y) pixel tuples so they can be unit
tested without a camera; `GestureDetector` feeds them MediaPipe landmarks.
"""

import math
from typing import NamedTuple

import cv2
import mediapipe as mp

# MediaPipe hand landmark indices
WRIST = 0
INDEX_MCP, MIDDLE_MCP = 5, 9
INDEX_PIP, INDEX_TIP = 6, 8
MIDDLE_PIP, MIDDLE_TIP = 10, 12
RING_PIP, RING_TIP = 14, 16
PINKY_PIP, PINKY_TIP = 18, 20

# MediaPipe face mesh landmark indices
FOREHEAD = 151  # middle of the forehead
FACE_LEFT, FACE_RIGHT = 234, 454  # cheek edges, used for face width


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def is_extended(hand, pip, tip):
    """A finger is extended when its tip is clearly farther from the wrist than its middle joint."""
    return dist(hand[WRIST], hand[tip]) > dist(hand[WRIST], hand[pip]) * 1.15


def is_two_finger_sign(hand):
    """Index and middle extended and held together; ring and pinky folded."""
    if not (is_extended(hand, INDEX_PIP, INDEX_TIP) and is_extended(hand, MIDDLE_PIP, MIDDLE_TIP)):
        return False
    if is_extended(hand, RING_PIP, RING_TIP) or is_extended(hand, PINKY_PIP, PINKY_TIP):
        return False
    # The two fingertips should be roughly side by side, not in a "V".
    finger_len = dist(hand[INDEX_PIP], hand[INDEX_TIP])
    return dist(hand[INDEX_TIP], hand[MIDDLE_TIP]) < finger_len * 1.6


def fingers_on_forehead(hand, forehead, face_width, radius=0.45):
    """True if the two fingertips touch the forehead area."""
    tips = ((hand[INDEX_TIP][0] + hand[MIDDLE_TIP][0]) / 2,
            (hand[INDEX_TIP][1] + hand[MIDDLE_TIP][1]) / 2)
    return dist(tips, forehead) < radius * face_width


def is_instant_transmission(hand, forehead, face_width, radius=0.45):
    return is_two_finger_sign(hand) and fingers_on_forehead(hand, forehead, face_width, radius)


def finger_axis(hand):
    """Segment from the knuckles to the tips of the index + middle pair."""
    base = ((hand[INDEX_MCP][0] + hand[MIDDLE_MCP][0]) / 2, (hand[INDEX_MCP][1] + hand[MIDDLE_MCP][1]) / 2)
    tip = ((hand[INDEX_TIP][0] + hand[MIDDLE_TIP][0]) / 2, (hand[INDEX_TIP][1] + hand[MIDDLE_TIP][1]) / 2)
    return base, tip


def _point_segment_dist(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    length2 = ax * ax + ay * ay
    if length2 == 0:
        return dist(p, a)
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / length2))
    return dist(p, (a[0] + t * ax, a[1] + t * ay))


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def segment_distance(a1, a2, b1, b2):
    """Shortest distance between segments a1-a2 and b1-b2 (0 if they cross)."""
    d1, d2 = _cross(b1, b2, a1), _cross(b1, b2, a2)
    d3, d4 = _cross(a1, a2, b1), _cross(a1, a2, b2)
    if d1 * d2 < 0 and d3 * d4 < 0:
        return 0.0
    return min(_point_segment_dist(a1, b1, b2), _point_segment_dist(a2, b1, b2),
               _point_segment_dist(b1, a1, a2), _point_segment_dist(b2, a1, a2))


def is_clone_sign(hand_a, hand_b, max_cos=0.6, touch=0.35):
    """Both hands make the two-finger sign and the finger pairs cross in a "+".

    max_cos: the pairs must be at least ~53 degrees apart (cos <= 0.6).
    touch:   the pairs must come within this fraction of a finger length.
    """
    if not (is_two_finger_sign(hand_a) and is_two_finger_sign(hand_b)):
        return False
    a1, a2 = finger_axis(hand_a)
    b1, b2 = finger_axis(hand_b)
    la, lb = dist(a1, a2), dist(b1, b2)
    if la == 0 or lb == 0:
        return False
    cos = abs((a2[0] - a1[0]) * (b2[0] - b1[0]) + (a2[1] - a1[1]) * (b2[1] - b1[1])) / (la * lb)
    if cos > max_cos:
        return False
    return segment_distance(a1, a2, b1, b2) < touch * (la + lb) / 2


class Gestures(NamedTuple):
    teleport: bool = False  # two fingers on the forehead
    clone: bool = False  # both hands crossed in the clone sign


class GestureDetector:
    """Runs MediaPipe Hands + Face Mesh on a frame and reports the pose."""

    # If the hand hides the face, reuse the last face position for this many frames.
    FACE_MEMORY_FRAMES = 15

    def __init__(self, radius=0.45):
        self.radius = radius
        self._hands = mp.solutions.hands.Hands(
            max_num_hands=2, model_complexity=0,
            min_detection_confidence=0.6, min_tracking_confidence=0.5,
        )
        self._face = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1, refine_landmarks=False,
            min_detection_confidence=0.5, min_tracking_confidence=0.5,
        )
        self._last_face = None
        self._face_age = 0
        self.debug = {}

    @staticmethod
    def _to_px(landmarks, w, h):
        return [(p.x * w, p.y * h) for p in landmarks.landmark]

    def detect(self, frame_bgr):
        """Return which gestures are visible in this frame as a `Gestures` tuple."""
        h, w = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        face_res = self._face.process(rgb)
        hand_res = self._hands.process(rgb)

        if face_res.multi_face_landmarks:
            pts = self._to_px(face_res.multi_face_landmarks[0], w, h)
            self._last_face = (pts[FOREHEAD], dist(pts[FACE_LEFT], pts[FACE_RIGHT]))
            self._face_age = 0
        else:
            self._face_age += 1
            if self._face_age > self.FACE_MEMORY_FRAMES:
                self._last_face = None

        self.debug = {"forehead": None, "hands": [], "hit": False, "clone": False,
                      "width": w, "height": h}
        if not hand_res.multi_hand_landmarks:
            return Gestures()
        hands = [self._to_px(lms, w, h) for lms in hand_res.multi_hand_landmarks]
        self.debug["hands"] = hands

        # The two-handed clone sign wins, so it never also fires a teleport.
        if len(hands) == 2 and is_clone_sign(hands[0], hands[1]):
            self.debug["clone"] = True
            return Gestures(clone=True)

        if self._last_face is None:
            return Gestures()
        forehead, face_width = self._last_face
        self.debug["forehead"] = (forehead, face_width * self.radius)
        for hand in hands:
            if is_instant_transmission(hand, forehead, face_width, self.radius):
                self.debug["hit"] = True
                return Gestures(teleport=True)
        return Gestures()

    def close(self):
        self._hands.close()
        self._face.close()
