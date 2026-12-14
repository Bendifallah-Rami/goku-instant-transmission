"""Status overlay drawn on the local preview window only (never sent to the meeting)."""

import cv2

GREEN = (80, 220, 80)
ORANGE = (0, 165, 255)
CYAN = (255, 230, 120)
WHITE = (255, 255, 255)


def _text(img, msg, org, color=WHITE, scale=0.6):
    cv2.putText(img, msg, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, msg, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


def draw_hud(img, invisible, progress, coverage, fps, vcam_on, message=None,
             clones_on=False, clone_count=0, clone_progress=0.0):
    out = img.copy()
    status = "INVISIBLE" if invisible else "VISIBLE"
    _text(out, status, (16, 32), ORANGE if invisible else GREEN, 0.9)
    if clones_on:
        _text(out, f"CLONES x{clone_count}", (200, 32), CYAN, 0.9)
    _text(out, f"{fps:4.1f} fps   background seen: {coverage * 100:3.0f}%   "
               f"virtual cam: {'on' if vcam_on else 'off'}", (16, 60))
    _text(out, "[space] teleport  [c] clones  [b] capture background  [d] debug  [q] quit",
          (16, out.shape[0] - 16), scale=0.5)

    if progress > 0:  # charging bar while the gesture is held
        w = int(240 * progress)
        cv2.rectangle(out, (16, 74), (256, 86), WHITE, 1)
        cv2.rectangle(out, (16, 74), (16 + w, 86), CYAN, -1)
    if clone_progress > 0:  # second bar for the clone sign
        w = int(240 * clone_progress)
        cv2.rectangle(out, (16, 92), (256, 104), WHITE, 1)
        cv2.rectangle(out, (16, 92), (16 + w, 104), GREEN, -1)

    if message:
        size = cv2.getTextSize(message, cv2.FONT_HERSHEY_SIMPLEX, 1.4, 3)[0]
        x = (out.shape[1] - size[0]) // 2
        y = out.shape[0] // 2
        _text(out, message, (x, y), ORANGE, 1.4)
    return out


def draw_debug(img, debug):
    """Show the forehead target and hand landmarks used by the detector."""
    if not debug:
        return img
    h, w = img.shape[:2]
    forehead = debug.get("forehead")
    hit = debug.get("hit")
    # Detector coordinates come from a resized frame; scale them back.
    sx = w / debug.get("width", w)
    sy = h / debug.get("height", h)
    if debug.get("clone"):
        _text(img, "clone sign", (16, 130), GREEN, 0.7)
    if forehead:
        (fx, fy), r = forehead
        cv2.circle(img, (int(fx * sx), int(fy * sy)), int(r * sx), GREEN if hit else ORANGE, 2)
    for hand in debug.get("hands", []):
        for i in (8, 12):
            x, y = hand[i]
            cv2.circle(img, (int(x * sx), int(y * sy)), 6, CYAN, -1)
    return img
